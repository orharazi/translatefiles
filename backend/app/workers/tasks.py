"""
Celery tasks for asynchronous translation processing.

This module defines Celery tasks for processing translation jobs and
maintenance operations.
"""

import logging
import os
import traceback
from typing import Optional
from celery import Task
from celery.exceptions import SoftTimeLimitExceeded, MaxRetriesExceededError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.config import settings
from app.workers.celery_app import celery_app
from app.models.job import Job, JobStatus
from app.services.job_service import JobService
from app.services.websocket_service import (
    broadcast_progress_sync,
    broadcast_job_status_sync,
    broadcast_extracted_text_sync
)

logger = logging.getLogger(__name__)

# Database setup
engine = create_engine(settings.database_url, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class DatabaseTask(Task):
    """
    Base task class with database session management.

    Provides a database session for each task execution and ensures
    proper cleanup.
    """

    _db: Optional[Session] = None

    @property
    def db(self) -> Session:
        """Get or create database session."""
        if self._db is None:
            self._db = SessionLocal()
        return self._db

    def after_return(self, *args, **kwargs):
        """Close database session after task completion."""
        if self._db is not None:
            self._db.close()
            self._db = None


@celery_app.task(
    bind=True,
    base=DatabaseTask,
    name="app.workers.tasks.process_translation_job",
    max_retries=3,
    default_retry_delay=60,
)
def process_translation_job(self: DatabaseTask, job_id: str) -> dict:
    """
    Process a translation job asynchronously.

    This task orchestrates the entire translation pipeline:
    1. Load job from database
    2. Parse the input file
    3. Translate content in batches
    4. Reconstruct output file
    5. Save and update job status

    Args:
        job_id: Unique job identifier

    Returns:
        Dictionary with job result information

    Raises:
        Exception: If processing fails after all retries
    """
    job_service = JobService(self.db)
    job = None

    try:
        logger.info(f"Starting translation job {job_id}")

        # Get job from database
        job = job_service.get_job(job_id)
        if not job:
            logger.error(f"Job {job_id} not found in database")
            return {"success": False, "error": "Job not found"}

        # Check if job was cancelled before we started
        if job.status == JobStatus.CANCELLED:
            logger.info(f"Job {job_id} was cancelled before processing started")
            return {"success": False, "job_id": job_id, "message": "Job was cancelled"}

        # Update job status to processing
        job_service.update_job_status(job_id, JobStatus.PROCESSING, progress=0.0)
        broadcast_job_status_sync(job_id, "processing", "Starting translation")

        # Validate input file exists
        if not os.path.exists(job.input_path):
            raise FileNotFoundError(f"Input file not found: {job.input_path}")

        # Stage 1: Parse the document (10% progress)
        logger.info(f"Parsing file: {job.input_path}")
        broadcast_progress_sync(job_id, 5.0, "parsing", "Extracting content from file")

        parsed_content = _parse_file(job)

        # Broadcast extracted text so user can see what was extracted
        extracted_text = parsed_content.get("text_content", "")
        if extracted_text:
            # Convert list to string if needed
            if isinstance(extracted_text, list):
                extracted_text_str = " ".join(extracted_text)
            else:
                extracted_text_str = extracted_text

            broadcast_extracted_text_sync(
                job_id=job_id,
                extracted_text=extracted_text_str,
                text_length=len(extracted_text_str),
                file_type=job.file_type.value
            )
            logger.info(f"Extracted {len(extracted_text_str)} characters from {job.file_type.value}")

        broadcast_progress_sync(job_id, 10.0, "parsing", "Content extracted successfully")

        # Check if job was cancelled after parsing
        job = job_service.get_job(job_id)
        if job.status == JobStatus.CANCELLED:
            logger.info(f"Job {job_id} was cancelled during processing")
            return {"success": False, "job_id": job_id, "message": "Job was cancelled"}

        # Stage 2: Translate content (10% - 80% progress)
        logger.info(f"Translating content from {job.source_language} to {job.target_language}")
        broadcast_progress_sync(job_id, 15.0, "translating", "Starting translation")

        translated_content = _translate_content(
            job=job,
            parsed_content=parsed_content,
            progress_callback=lambda progress: _update_translation_progress(
                job_id, progress
            )
        )

        broadcast_progress_sync(job_id, 80.0, "translating", "Translation completed")

        # Check if job was cancelled after translation
        job = job_service.get_job(job_id)
        if job.status == JobStatus.CANCELLED:
            logger.info(f"Job {job_id} was cancelled during processing")
            return {"success": False, "job_id": job_id, "message": "Job was cancelled"}

        # Stage 3: Reconstruct the document (80% - 95% progress)
        logger.info(f"Reconstructing translated file")
        broadcast_progress_sync(job_id, 85.0, "reconstructing", "Building output file")

        output_path = _reconstruct_file(job, parsed_content, translated_content)

        broadcast_progress_sync(job_id, 95.0, "reconstructing", "Output file created")

        # Stage 4: Finalize (95% - 100% progress)
        logger.info(f"Finalizing job {job_id}")
        broadcast_progress_sync(job_id, 96.0, "finalizing", "Saving results")

        # Update job with output file
        output_file_name = os.path.basename(output_path)
        job_service.set_output_path(job_id, output_path)

        broadcast_progress_sync(job_id, 97.0, "finalizing", "Initializing versions")

        # Initialize version 1
        from datetime import datetime
        job = job_service.get_job(job_id)
        if job and not job.versions:
            version_info = {
                "version": 1,
                "file_path": output_path,
                "file_name": output_file_name,
                "created_at": datetime.utcnow().isoformat(),
                "modified_segments_count": 0
            }
            job.set_versions([version_info])
            job.current_version = 1
            job.modified_segments_count = 0
            job_service.db.commit()
            logger.info(f"Initialized version 1 for job {job_id}")

        broadcast_progress_sync(job_id, 98.0, "finalizing", "Saving translation data")

        # Save translation texts for review feature
        # For segment pipeline, preserve structure with double newlines as separator
        if translated_content.get("additional_data", {}).get("use_segment_pipeline"):
            manifest = parsed_content.get("additional_data", {}).get("manifest")
            translated_segments = translated_content.get("additional_data", {}).get("translated_segments")

            if manifest and translated_segments:
                # Join segments with double newlines to preserve paragraph structure
                # This allows segments to contain single newlines internally
                original_text = "\n\n".join([seg.text for seg in manifest.segments])
                translated_text_str = "\n\n".join([trans.translated_text for trans in translated_segments])

                logger.info(
                    f"Saved translation texts for job {job_id}: "
                    f"original={len(original_text)} chars, translated={len(translated_text_str)} chars"
                )

                # Save segment-level translation data with detected languages
                import json
                segments_data = []
                for orig_seg, trans_seg in zip(manifest.segments, translated_segments):
                    segments_data.append({
                        "segment_id": orig_seg.id,
                        "original_text": orig_seg.text,
                        "translated_text": trans_seg.translated_text,
                        "detected_language": trans_seg.detected_source_language,
                        "language_confidence": trans_seg.source_language_confidence,
                        "status": trans_seg.status.value if hasattr(trans_seg.status, 'value') else str(trans_seg.status)
                    })

                # Save to JSON file in processed directory
                output_dir = os.path.dirname(job.output_path) if job.output_path else f"./user-generated-data/processed/{job_id}"
                os.makedirs(output_dir, exist_ok=True)
                segments_file = os.path.join(output_dir, "translation_segments.json")

                with open(segments_file, 'w', encoding='utf-8') as f:
                    json.dump(segments_data, f, ensure_ascii=False, indent=2)

                logger.info(f"Saved {len(segments_data)} translation segments to {segments_file}")
            else:
                original_text = ""
                translated_text_str = ""
        else:
            # Legacy pipeline: use original logic
            original_text = parsed_content.get("text_content", "")
            translated_text_str = translated_content.get("text_content", "")

            # Convert lists to strings if needed
            if isinstance(original_text, list):
                original_text = " ".join(str(item) for item in original_text)
            if isinstance(translated_text_str, list):
                translated_text_str = " ".join(str(item) for item in translated_text_str)

        if original_text and translated_text_str:
            job_service.save_translation_texts(
                job_id=job_id,
                original_text=str(original_text),
                translated_text=str(translated_text_str)
            )
            logger.info(f"Saved translation texts for job {job_id}")

        job_service.update_job_status(job_id, JobStatus.COMPLETED, progress=100.0)

        broadcast_progress_sync(job_id, 100.0, "completed", "Translation completed successfully")
        broadcast_job_status_sync(
            job_id,
            "completed",
            "Translation completed successfully",
            output_file=output_file_name
        )

        logger.info(f"Job {job_id} completed successfully")

        return {
            "success": True,
            "job_id": job_id,
            "output_path": output_path,
            "output_file_name": output_file_name
        }

    except SoftTimeLimitExceeded:
        error_msg = f"Job {job_id} exceeded time limit"
        logger.error(error_msg)
        if job:
            job_service.mark_job_failed(job_id, error_msg)
            broadcast_job_status_sync(job_id, "failed", error_message=error_msg)
        raise

    except Exception as exc:
        error_msg = f"Error processing job {job_id}: {str(exc)}"
        error_details = traceback.format_exc()
        logger.error(f"{error_msg}\n{error_details}")

        if job:
            # Check if we can retry
            if job.retry_count < settings.celery_task_max_retries:
                job_service.increment_retry_count(job_id)
                logger.info(
                    f"Retrying job {job_id} (attempt {job.retry_count + 1}/"
                    f"{settings.celery_task_max_retries})"
                )
                broadcast_progress_sync(
                    job_id,
                    job.progress,
                    "retrying",
                    f"Retrying after error (attempt {job.retry_count + 1})"
                )
                # Retry the task
                raise self.retry(exc=exc, countdown=60 * (2 ** job.retry_count))
            else:
                # Max retries exceeded, mark as failed
                job_service.mark_job_failed(job_id, error_msg)
                broadcast_job_status_sync(job_id, "failed", error_message=error_msg)

        return {
            "success": False,
            "job_id": job_id,
            "error": error_msg
        }


def _parse_file(job: Job) -> dict:
    """
    Parse the input file and extract content.

    For PDFs: Uses new segment-based extraction (PDFSegmentExtractor)
    For others: Uses legacy parsers

    Args:
        job: Job object

    Returns:
        Dictionary with parsed content and metadata

    Raises:
        Exception: If parsing fails
    """
    from app.core.parsers.pptx_parser import PPTXParser
    from app.core.parsers.pdf_parser import PDFParser
    from app.core.parsers.docx_parser import DOCXParser
    from app.models.job import JobType

    # All file types (PDF, DOCX, PPTX) use segment-based extraction
    if job.file_type in [JobType.PDF, JobType.DOCX, JobType.PPTX]:
        from app.services.websocket_service import get_websocket_service

        if job.file_type == JobType.PDF:
            from app.core.extractors.segment_extractor import PDFSegmentExtractor
            logger.info(f"Using segment-based extraction for PDF: {job.input_path}")
            extractor = PDFSegmentExtractor(job_id=job.id)
            manifest = extractor.extract(job.input_path)
        elif job.file_type == JobType.DOCX:
            from app.core.extractors.docx_segment_extractor import DOCXSegmentExtractor
            logger.info(f"Using segment-based extraction for DOCX: {job.input_path}")
            extractor = DOCXSegmentExtractor()
            manifest = extractor.extract(job.input_path, job_id=job.id)
        else:  # PPTX
            from app.core.extractors.pptx_segment_extractor import PPTXSegmentExtractor
            logger.info(f"Using segment-based extraction for PPTX: {job.input_path}")
            extractor = PPTXSegmentExtractor(job_id=job.id)
            manifest = extractor.extract(job.input_path)

        logger.info(f"Extracted {manifest.total_segments} segments ({manifest.total_chars} chars)")

        # Broadcast extraction complete event
        websocket_service = get_websocket_service()
        if websocket_service:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if not loop.is_running():
                    loop.run_until_complete(
                        websocket_service.broadcast_extraction_complete(
                            job_id=job.id,
                            total_segments=manifest.total_segments,
                            total_chars=manifest.total_chars,
                            segments_preview=[
                                {
                                    "id": seg.id,
                                    "text": seg.text[:100],
                                    "page": seg.location.page_index
                                }
                                for seg in manifest.segments[:5]
                            ]
                        )
                    )
            except Exception as e:
                logger.warning(f"Failed to broadcast extraction complete: {e}")

        # Store manifest in additional_data for later stages
        return {
            "text_content": [seg.text for seg in manifest.segments],
            "metadata": manifest.original_metadata,
            "file_type": manifest.file_type,
            "original_path": job.input_path,
            "additional_data": {
                "use_segment_pipeline": True,
                "manifest": manifest  # Store the full manifest object
            }
        }

    # All file types should go through segment pipeline
    raise ValueError(
        f"File type {job.file_type} should use segment-based pipeline. "
        f"Check the code path above."
    )


def _translate_content(
    job: Job,
    parsed_content: dict,
    progress_callback
) -> dict:
    """
    Translate the parsed content.

    For PDFs with segment pipeline: Uses SegmentTranslator
    For others: Uses legacy BatchTranslator

    Args:
        job: Job object
        parsed_content: Parsed content dictionary
        progress_callback: Callback function for progress updates

    Returns:
        Dictionary with translated content

    Raises:
        Exception: If translation fails
    """
    # Check if we should use segment pipeline
    use_segment_pipeline = parsed_content.get("additional_data", {}).get("use_segment_pipeline", False)

    if use_segment_pipeline:
        # Segment-based translation for PDFs with Hunyuan-MT-7B
        from app.core.translators.segment_translator import SegmentTranslator
        from app.core.translators.hunyuan_translator import HunyuanTranslator
        from app.services.websocket_service import get_websocket_service
        import asyncio

        logger.info("Using segment-based translation pipeline with Hunyuan-MT-7B")

        # Get manifest from parsed content
        manifest = parsed_content["additional_data"]["manifest"]

        # Check if target language is supported by Hunyuan
        if not HunyuanTranslator.is_language_supported(job.target_language):
            raise ValueError(
                f"Target language '{job.target_language}' not supported by Hunyuan-MT-7B. "
                f"Supported languages: {', '.join(sorted(HunyuanTranslator.HUNYUAN_LANGUAGE_CODES.keys()))}"
            )

        # Initialize Hunyuan translator (API-only)
        hf_translator = HunyuanTranslator(
            model_name=settings.hunyuan_model,
            api_token=settings.hunyuan_token if settings.hunyuan_token else None,
            endpoint_url=settings.hunyuan_endpoint_url
        )
        logger.info(f"Using Hunyuan translator: {settings.hunyuan_model} (API) for target language: {job.target_language}")

        # Initialize segment translator with WebSocket support
        segment_translator = SegmentTranslator(
            translator=hf_translator,
            websocket_service=get_websocket_service(),
            batch_size=5
        )

        # Translate all segments
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            # NOTE: source_language=None triggers automatic language detection per segment
            # This enables multi-language document support (e.g., English + Arabic + Chinese in same doc)
            translated_segments = loop.run_until_complete(
                segment_translator.translate_segments(
                    segments=manifest.segments,
                    source_language=None,  # Auto-detect language for each segment!
                    target_language=job.target_language,
                    job_id=job.id
                )
            )
        finally:
            loop.close()

        logger.info(f"Segment translation complete: {len(translated_segments)} segments")

        # Return with manifest and translations
        return {
            "text_content": [ts.translated_text for ts in translated_segments],
            "metadata": parsed_content["metadata"],
            "file_type": parsed_content["file_type"],
            "additional_data": {
                "use_segment_pipeline": True,
                "manifest": manifest,
                "translated_segments": translated_segments
            }
        }

    # All files should use segment pipeline - this code path should not be reached
    raise ValueError(
        "Non-segment translation path is deprecated. All files should use segment-based pipeline. "
        "Please ensure your file is being parsed with segment extraction enabled."
    )


def _reconstruct_file(
    job: Job,
    parsed_content: dict,
    translated_content: dict
) -> str:
    """
    Reconstruct the output file with translated content.

    Args:
        job: Job object
        parsed_content: Original parsed content
        translated_content: Translated content

    Returns:
        Path to output file

    Raises:
        Exception: If reconstruction fails
    """
    from app.core.reconstructors.pptx_reconstructor import PPTXReconstructor
    from app.core.reconstructors.pdf_reconstructor import PDFReconstructor
    from app.core.reconstructors.docx_reconstructor import DOCXReconstructor
    from app.models.job import JobType

    # Create output directory
    output_dir = settings.get_processed_path(job.id)
    os.makedirs(output_dir, exist_ok=True)

    # Generate output filename
    base_name = os.path.splitext(job.file_name)[0]
    extension = os.path.splitext(job.file_name)[1]
    output_file_name = f"{base_name}_translated_{job.target_language}{extension}"
    output_path = os.path.join(output_dir, output_file_name)

    # Select appropriate reconstructor
    reconstructor_map = {
        JobType.PPTX: PPTXReconstructor,
        JobType.PDF: PDFReconstructor,
        JobType.DOCX: DOCXReconstructor,
    }

    reconstructor_class = reconstructor_map.get(job.file_type)
    if not reconstructor_class:
        raise ValueError(f"Unsupported file type: {job.file_type}")

    # Initialize reconstructor
    reconstructor = reconstructor_class()

    # Check if we should use segment-based reconstruction
    use_segment_pipeline = translated_content.get("additional_data", {}).get("use_segment_pipeline", False)

    if use_segment_pipeline and job.file_type == JobType.PDF:
        # Segment-based reconstruction for PDFs
        from app.core.reconstructors.segment_pdf_reconstructor import SegmentPDFReconstructor
        from app.services.websocket_service import get_websocket_service

        logger.info("Using segment-based reconstruction for PDF")

        segment_reconstructor = SegmentPDFReconstructor()

        manifest = translated_content["additional_data"]["manifest"]
        translated_segments = translated_content["additional_data"]["translated_segments"]

        # Reconstruct PDF with exact coordinate placement
        segment_reconstructor.reconstruct(
            manifest=manifest,
            translations=translated_segments,
            output_path=output_path,
            target_language=job.target_language,
            websocket_service=get_websocket_service(),
            job_id=job.id
        )

        logger.info(f"Segment-based PDF reconstruction complete: {output_path}")
        return output_path

    if use_segment_pipeline and job.file_type in [JobType.DOCX, JobType.PPTX]:
        # Segment-based reconstruction for DOCX and PPTX
        from app.models.segment import ReconstructionPlan

        if job.file_type == JobType.DOCX:
            from app.core.reconstructors.segment_docx_reconstructor import SegmentDOCXReconstructor
            logger.info("Using segment-based reconstruction for DOCX")
            segment_reconstructor = SegmentDOCXReconstructor()
        else:  # PPTX
            from app.core.reconstructors.segment_pptx_reconstructor import SegmentPPTXReconstructor
            logger.info("Using segment-based reconstruction for PPTX")
            segment_reconstructor = SegmentPPTXReconstructor()

        manifest = translated_content["additional_data"]["manifest"]
        translated_segments = translated_content["additional_data"]["translated_segments"]

        # Create reconstruction plan
        plan = ReconstructionPlan(
            job_id=job.id,
            original_manifest=manifest,
            translations=translated_segments,
            output_path=output_path,
            preserve_layout=True,
            validate_ids=True
        )

        # Reconstruct with segment mapping
        segment_reconstructor.reconstruct(plan, output_path)

        logger.info(f"Segment-based {job.file_type.value} reconstruction complete: {output_path}")
        return output_path

    # Legacy reconstruction for other file types
    # Reconstruct file - pass parameters matching reconstructor interface
    translated_text = translated_content["text_content"]
    if not isinstance(translated_text, list):
        translated_text = [translated_text]

    structure_info = parsed_content.get("additional_data", {}).get("structure_info", {})

    # PDF reconstructor accepts target_language parameter (for RTL support)
    # Other reconstructors don't need it
    if job.file_type == JobType.PDF:
        reconstructor.reconstruct(
            translated_text=translated_text,
            structure_info=structure_info,
            output_path=output_path,
            metadata=parsed_content["metadata"],
            target_language=job.target_language
        )
    elif job.file_type == JobType.DOCX:
        # DOCX uses: translated_text, structure_info, output_path, metadata
        reconstructor.reconstruct(
            translated_text=translated_text,
            structure_info=structure_info,
            output_path=output_path,
            metadata=parsed_content["metadata"]
        )
    elif job.file_type == JobType.PPTX:
        # PPTX uses: translated_content, original_metadata, output_path
        reconstructor.reconstruct(
            translated_content=translated_text,
            original_metadata=parsed_content["metadata"],
            output_path=output_path
        )
    else:
        # Fallback for any other types
        reconstructor.reconstruct(
            translated_text=translated_text,
            structure_info=structure_info,
            output_path=output_path,
            metadata=parsed_content["metadata"]
        )

    return output_path


def _update_translation_progress(job_id: str, progress: float) -> None:
    """
    Update translation progress and broadcast via WebSocket.

    Args:
        job_id: Job ID
        progress: Progress percentage
    """
    from app.models.job import JobStatus
    db = SessionLocal()
    try:
        job_service = JobService(db)
        job_service.update_job_status(job_id, JobStatus.PROCESSING, progress=progress)
        broadcast_progress_sync(job_id, progress, "translating", "Translating content")
    finally:
        db.close()


@celery_app.task(
    name="app.workers.tasks.cleanup_expired_files",
    ignore_result=True
)
def cleanup_expired_files() -> dict:
    """
    Periodic task to cleanup expired files and jobs.

    This task runs hourly to remove completed jobs that have exceeded
    the expiry time defined in settings.

    Returns:
        Dictionary with cleanup statistics
    """
    db = SessionLocal()
    try:
        logger.info("Starting cleanup of expired files")

        job_service = JobService(db)
        cleaned_count = job_service.cleanup_expired_jobs()

        logger.info(f"Cleaned up {cleaned_count} expired jobs")

        return {
            "success": True,
            "cleaned_count": cleaned_count
        }

    except Exception as e:
        logger.error(f"Error during cleanup: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e)
        }
    finally:
        db.close()


@celery_app.task(
    name="app.workers.tasks.cancel_job",
    ignore_result=True
)
def cancel_job(job_id: str) -> dict:
    """
    Cancel a running job.

    Args:
        job_id: Job ID to cancel

    Returns:
        Dictionary with cancellation result
    """
    db = SessionLocal()
    try:
        logger.info(f"Cancelling job {job_id}")

        job_service = JobService(db)
        job = job_service.update_job_status(job_id, JobStatus.CANCELLED)

        if job:
            broadcast_job_status_sync(job_id, "cancelled", "Job cancelled by user")
            logger.info(f"Job {job_id} cancelled successfully")
            return {"success": True, "job_id": job_id}
        else:
            logger.warning(f"Job {job_id} not found for cancellation")
            return {"success": False, "error": "Job not found"}

    except Exception as e:
        logger.error(f"Error cancelling job {job_id}: {e}", exc_info=True)
        return {"success": False, "error": str(e)}
    finally:
        db.close()
