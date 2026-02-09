"""
Main Translation Pipeline Orchestrator.

Coordinates the complete translation workflow: parsing, translating,
and reconstructing files with progress tracking and error recovery.
"""

import os
from typing import Optional, Dict, Any, Callable
from pathlib import Path
import structlog

from app.core.translators.batch_processor import BatchTranslator
from app.core.translators.errors import AIServiceError
from app.config import settings

logger = structlog.get_logger(__name__)


class PipelineError(Exception):
    """Base exception for pipeline errors."""
    pass


class ParseError(PipelineError):
    """Error parsing document."""
    pass


class ReconstructionError(PipelineError):
    """Error reconstructing document."""
    pass


class TranslationPipeline:
    """
    Main translation pipeline orchestrator.

    Coordinates parsing, translation, and reconstruction of documents
    with progress tracking and error recovery.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        storage_path: str = "./user-generated-data",
        chunk_size: int = 1500,
        chunk_overlap: int = 100,
        max_concurrent: int = 5
    ):
        """
        Initialize translation pipeline.

        Args:
            api_key: Optional API key (uses settings if not provided)
            storage_path: Base path for file storage
            chunk_size: Target chunk size in tokens
            chunk_overlap: Overlap between chunks in tokens
            max_concurrent: Maximum concurrent translation requests
        """
        self.storage_path = Path(storage_path)
        self.uploads_path = self.storage_path / "uploads"
        self.processed_path = self.storage_path / "processed"
        self.temp_path = self.storage_path / "temp"

        # Create directories if they don't exist
        self.uploads_path.mkdir(parents=True, exist_ok=True)
        self.processed_path.mkdir(parents=True, exist_ok=True)
        self.temp_path.mkdir(parents=True, exist_ok=True)

        # Store API key for later translator initialization
        self.api_key = api_key
        self.translator = None  # Will be initialized in _get_translator() based on languages
        self.batch_processor = None  # Will be initialized when translator is ready
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.max_concurrent = max_concurrent

        logger.info(
            "pipeline_initialized",
            storage_path=str(storage_path),
            chunk_size=self.chunk_size,
            max_concurrent=self.max_concurrent
        )

    def _get_translator(self, source_language: Optional[str], target_language: str):
        """
        Get Hunyuan translator.

        Args:
            source_language: Source language code (optional)
            target_language: Target language code

        Returns:
            HunyuanTranslator instance

        Raises:
            ValueError: If languages are not supported by Hunyuan
        """
        from app.core.translators.hunyuan_translator import HunyuanTranslator

        # Check if both languages are supported by Hunyuan
        source_supported = HunyuanTranslator.is_language_supported(source_language) if source_language else True
        target_supported = HunyuanTranslator.is_language_supported(target_language)

        if not source_supported or not target_supported:
            unsupported = []
            if not source_supported and source_language:
                unsupported.append(f"source '{source_language}'")
            if not target_supported:
                unsupported.append(f"target '{target_language}'")
            error_msg = f"Language(s) not supported by Hunyuan: {', '.join(unsupported)}"
            logger.error("unsupported_language", message=error_msg)
            raise ValueError(error_msg)

        translator = HunyuanTranslator(
            model_name=settings.hunyuan_model,
            api_token=settings.hunyuan_token if settings.hunyuan_token else None,
            endpoint_url=settings.hunyuan_endpoint_url
        )
        logger.info(f"Pipeline using Hunyuan: {settings.hunyuan_model} (API) for {source_language or 'auto'} → {target_language}")

        return translator

    async def execute(
        self,
        file_path: str,
        source_language: str,
        target_language: str,
        glossary: Optional[Dict[str, str]] = None,
        progress_callback: Optional[Callable[[str, int, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Execute complete translation pipeline.

        Args:
            file_path: Path to file to translate
            source_language: Source language code or name
            target_language: Target language code or name
            glossary: Optional glossary for consistent translations
            progress_callback: Optional callback(stage, progress, message)
                stage: 'parsing', 'translating', 'reconstructing'
                progress: 0-100
                message: Status message

        Returns:
            Dictionary containing:
                - output_path: Path to translated file
                - total_chunks: Number of chunks processed
                - total_cost: Total cost in USD
                - input_tokens: Total input tokens
                - output_tokens: Total output tokens
                - failed_chunks: Number of failed chunks

        Raises:
            PipelineError: If pipeline fails
            FileNotFoundError: If file doesn't exist
        """
        file_path = Path(file_path)

        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        file_extension = file_path.suffix.lower()

        logger.info(
            "pipeline_execution_started",
            file_path=str(file_path),
            file_type=file_extension,
            source_language=source_language,
            target_language=target_language
        )

        # Initialize translator based on language support
        self.translator = self._get_translator(source_language, target_language)
        self.batch_processor = BatchTranslator(
            translator=self.translator,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            max_concurrent=self.max_concurrent
        )

        try:
            # Stage 1: Parse file
            if progress_callback:
                progress_callback("parsing", 0, "Parsing file...")

            parsed_content = await self._parse_file(
                file_path=file_path,
                file_type=file_extension,
                progress_callback=lambda p, m: progress_callback("parsing", p, m) if progress_callback else None
            )

            if progress_callback:
                progress_callback("parsing", 100, "Parsing complete")

            # Stage 2: Translate content
            if progress_callback:
                progress_callback("translating", 0, "Starting translation...")

            translation_result = await self._translate_content(
                content=parsed_content,
                source_language=source_language,
                target_language=target_language,
                glossary=glossary,
                progress_callback=lambda p, m: progress_callback("translating", p, m) if progress_callback else None
            )

            if progress_callback:
                progress_callback("translating", 100, "Translation complete")

            # Stage 3: Reconstruct file
            if progress_callback:
                progress_callback("reconstructing", 0, "Reconstructing file...")

            output_path = await self._reconstruct_file(
                parsed_content=parsed_content,
                translated_content=translation_result.translated_text,
                file_type=file_extension,
                original_path=file_path,
                progress_callback=lambda p, m: progress_callback("reconstructing", p, m) if progress_callback else None
            )

            if progress_callback:
                progress_callback("reconstructing", 100, "Reconstruction complete")

            result = {
                "output_path": str(output_path),
                "total_chunks": translation_result.total_chunks,
                "total_cost": translation_result.total_cost,
                "input_tokens": translation_result.total_input_tokens,
                "output_tokens": translation_result.total_output_tokens,
                "failed_chunks": translation_result.failed_chunks
            }

            logger.info(
                "pipeline_execution_completed",
                output_path=str(output_path),
                **result
            )

            return result

        except Exception as e:
            logger.error(
                "pipeline_execution_failed",
                file_path=str(file_path),
                error=str(e),
                error_type=type(e).__name__
            )
            raise PipelineError(f"Pipeline failed: {str(e)}") from e

    async def _parse_file(
        self,
        file_path: Path,
        file_type: str,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> Dict[str, Any]:
        """
        Parse file to extract content and metadata.

        Args:
            file_path: Path to file
            file_type: File extension
            progress_callback: Optional progress callback

        Returns:
            Parsed content dictionary

        Raises:
            ParseError: If parsing fails
        """
        logger.info("parsing_file", file_path=str(file_path), file_type=file_type)

        if progress_callback:
            progress_callback(10, f"Loading {file_type} file...")

        try:
            if file_type == ".pptx":
                from app.core.parsers.pptx_parser import PPTXParser
                parser = PPTXParser()
            elif file_type == ".pdf":
                from app.core.parsers.pdf_parser import PDFParser
                parser = PDFParser()
            elif file_type == ".docx":
                from app.core.parsers.docx_parser import DOCXParser
                parser = DOCXParser()
            else:
                raise ParseError(f"Unsupported file type: {file_type}")

            if progress_callback:
                progress_callback(50, "Extracting content...")

            # Parse the file
            # Note: This assumes parsers have a parse() method
            # The actual implementation will depend on the parser structure
            parsed_content = parser.parse(str(file_path))

            if progress_callback:
                progress_callback(100, "Parsing complete")

            logger.info(
                "file_parsed",
                file_type=file_type,
                content_length=len(str(parsed_content.get("text_content", "")))
            )

            return parsed_content

        except Exception as e:
            logger.error(
                "parsing_failed",
                file_path=str(file_path),
                error=str(e)
            )
            raise ParseError(f"Failed to parse file: {str(e)}") from e

    async def _translate_content(
        self,
        content: Dict[str, Any],
        source_language: str,
        target_language: str,
        glossary: Optional[Dict[str, str]] = None,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> Any:
        """
        Translate extracted content.

        Args:
            content: Parsed content dictionary
            source_language: Source language
            target_language: Target language
            glossary: Optional glossary
            progress_callback: Optional progress callback

        Returns:
            BatchTranslationResult

        Raises:
            AIServiceError: If translation fails
        """
        # Extract text content from parsed data
        # The structure depends on the parser implementation
        text_content = content.get("text_content", "")

        if isinstance(text_content, list):
            # Join list of text segments
            text_content = "\n\n".join(str(t) for t in text_content)
        else:
            text_content = str(text_content)

        logger.info(
            "translating_content",
            text_length=len(text_content),
            source_language=source_language,
            target_language=target_language
        )

        # Wrap progress callback to match batch processor signature
        def batch_progress_callback(current: int, total: int, message: str):
            if progress_callback:
                progress = int((current / total) * 100) if total > 0 else 0
                progress_callback(progress, message)

        # Use batch processor for translation
        result = await self.batch_processor.process_large_text(
            text=text_content,
            source_language=source_language,
            target_language=target_language,
            glossary=glossary,
            progress_callback=batch_progress_callback if progress_callback else None
        )

        logger.info(
            "content_translated",
            total_chunks=result.total_chunks,
            total_cost=result.total_cost,
            failed_chunks=result.failed_chunks
        )

        return result

    async def _reconstruct_file(
        self,
        parsed_content: Dict[str, Any],
        translated_content: str,
        file_type: str,
        original_path: Path,
        progress_callback: Optional[Callable[[int, str], None]] = None
    ) -> Path:
        """
        Reconstruct file with translated content.

        Args:
            parsed_content: Original parsed content with metadata
            translated_content: Translated text
            file_type: File extension
            original_path: Path to original file
            progress_callback: Optional progress callback

        Returns:
            Path to reconstructed file

        Raises:
            ReconstructionError: If reconstruction fails
        """
        logger.info(
            "reconstructing_file",
            file_type=file_type,
            content_length=len(translated_content)
        )

        if progress_callback:
            progress_callback(10, "Initializing reconstructor...")

        try:
            if file_type == ".pptx":
                from app.core.reconstructors.pptx_reconstructor import PPTXReconstructor
                reconstructor = PPTXReconstructor()
            elif file_type == ".pdf":
                from app.core.reconstructors.pdf_reconstructor import PDFReconstructor
                reconstructor = PDFReconstructor()
            elif file_type == ".docx":
                from app.core.reconstructors.docx_reconstructor import DOCXReconstructor
                reconstructor = DOCXReconstructor()
            else:
                raise ReconstructionError(f"Unsupported file type: {file_type}")

            if progress_callback:
                progress_callback(30, "Building document structure...")

            # Generate output filename
            output_filename = f"translated_{original_path.name}"
            output_path = self.processed_path / output_filename

            if progress_callback:
                progress_callback(60, "Applying translated content...")

            # Reconstruct the file
            # Note: This assumes reconstructors have a reconstruct() method
            reconstructor.reconstruct(
                parsed_content=parsed_content,
                translated_text=translated_content,
                output_path=str(output_path)
            )

            if progress_callback:
                progress_callback(100, "File saved")

            logger.info(
                "file_reconstructed",
                output_path=str(output_path),
                file_size=output_path.stat().st_size
            )

            return output_path

        except Exception as e:
            logger.error(
                "reconstruction_failed",
                file_type=file_type,
                error=str(e)
            )
            raise ReconstructionError(f"Failed to reconstruct file: {str(e)}") from e

    def get_usage_stats(self) -> Dict[str, Any]:
        """
        Get usage statistics for the pipeline.

        Returns:
            Dictionary with usage statistics
        """
        return self.translator.get_usage_stats()

    def reset_usage_stats(self):
        """Reset usage statistics."""
        self.translator.reset_usage_stats()

    def cleanup_temp_files(self):
        """Clean up temporary files."""
        try:
            for file in self.temp_path.glob("*"):
                if file.is_file():
                    file.unlink()
                    logger.debug("temp_file_deleted", file=str(file))
        except Exception as e:
            logger.warning("temp_cleanup_failed", error=str(e))
