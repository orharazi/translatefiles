"""
PDF document parser.

This module provides functionality to parse PDF files and extract
text content while preserving page structure and metadata.
"""

import os
from typing import Any, Dict, List, Optional
import logging

import pdfplumber
from PyPDF2 import PdfReader
import fitz  # PyMuPDF

from .base_parser import BaseParser, ParsedContent

logger = logging.getLogger(__name__)


class PDFParser(BaseParser):
    """
    Parser for PDF files.

    Extracts text content from PDFs while preserving page structure
    and metadata. Uses pdfplumber for text extraction and PyPDF2 for metadata.
    """

    def __init__(self):
        """Initialize the PDF parser."""
        super().__init__()
        self.supported_extensions = ['.pdf']

    def parse(self, file_path: str) -> ParsedContent:
        """
        Parse a PDF file and extract content.

        Args:
            file_path: Path to the PDF file

        Returns:
            ParsedContent containing extracted content and metadata

        Raises:
            FileNotFoundError: If the file does not exist
            ValueError: If the file is not a valid PDF
            Exception: For other parsing errors
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        if not self.validate_file(file_path):
            raise ValueError(f"Invalid PDF file: {file_path}")

        try:
            # Extract metadata using PyPDF2
            metadata = self._extract_metadata(file_path)

            # Extract content and structure using pdfplumber
            text_content, structure_info, page_count = self._extract_content(file_path)

            # Add structure info to metadata
            metadata['page_count'] = page_count

            return ParsedContent(
                text_content=text_content,
                metadata=metadata,
                file_type="pdf",
                original_path=file_path,
                additional_data={'structure_info': structure_info}
            )

        except Exception as e:
            raise Exception(f"Error parsing PDF file: {str(e)}")

    def _extract_metadata(self, file_path: str) -> Dict[str, Any]:
        """
        Extract metadata from the PDF.

        Args:
            file_path: Path to the PDF file

        Returns:
            Dictionary containing metadata
        """
        metadata = {}

        try:
            reader = PdfReader(file_path)

            if reader.metadata:
                metadata['title'] = reader.metadata.get('/Title', '')
                metadata['author'] = reader.metadata.get('/Author', '')
                metadata['subject'] = reader.metadata.get('/Subject', '')
                metadata['creator'] = reader.metadata.get('/Creator', '')
                metadata['producer'] = reader.metadata.get('/Producer', '')
                metadata['creation_date'] = str(reader.metadata.get('/CreationDate', ''))
                metadata['modification_date'] = str(reader.metadata.get('/ModDate', ''))

            # Clean up metadata values
            for key in metadata:
                if metadata[key] is None:
                    metadata[key] = ''
                elif isinstance(metadata[key], str):
                    metadata[key] = metadata[key].strip()

        except Exception:
            # If metadata extraction fails, continue with empty metadata
            pass

        return metadata

    def _extract_content(self, file_path: str) -> tuple[List[str], Dict[str, Any], int]:
        """
        Extract text content and structure from the PDF.

        Args:
            file_path: Path to the PDF file

        Returns:
            Tuple of (text_content, structure_info, page_count)
        """
        text_content = []
        structure_info = {'pages': []}

        try:
            with pdfplumber.open(file_path) as pdf:
                page_count = len(pdf.pages)

                for page_idx, page in enumerate(pdf.pages):
                    # Extract page information
                    page_info = self._extract_page_info(page, page_idx)
                    structure_info['pages'].append(page_info)

                    # Extract text from page
                    page_text = self._extract_page_text(page, page_info)
                    text_content.append(page_text)

                return text_content, structure_info, page_count

        except Exception as e:
            raise Exception(f"Error extracting PDF content: {str(e)}")

    def _extract_page_info(self, page, page_idx: int) -> Dict[str, Any]:
        """
        Extract structural information from a page.

        Args:
            page: pdfplumber page object
            page_idx: Index of the page

        Returns:
            Dictionary containing page information
        """
        page_info = {
            'index': page_idx,
            'width': float(page.width),
            'height': float(page.height),
            'rotation': page.rotation,
            'has_images': False,
            'has_tables': False,
            'tables': [],
            'chars': []
        }

        try:
            # Check for images
            if page.images:
                page_info['has_images'] = True
                page_info['image_count'] = len(page.images)

            # Extract table information
            tables = page.extract_tables()
            if tables:
                page_info['has_tables'] = True
                page_info['tables'] = self._process_tables(tables)

            # Extract character-level information for font analysis
            chars = page.chars
            if chars:
                # Sample first 100 characters for font info
                sample_chars = chars[:100] if len(chars) > 100 else chars
                page_info['chars'] = self._extract_font_info(sample_chars)

        except Exception:
            pass

        return page_info

    def _process_tables(self, tables: List[List[List[str]]]) -> List[Dict[str, Any]]:
        """
        Process extracted tables.

        Args:
            tables: List of tables (each table is a list of rows)

        Returns:
            List of table information dictionaries
        """
        processed_tables = []

        for table_idx, table in enumerate(tables):
            if not table:
                continue

            table_info = {
                'index': table_idx,
                'rows': len(table),
                'columns': len(table[0]) if table else 0,
                'data': table
            }
            processed_tables.append(table_info)

        return processed_tables

    def _extract_font_info(self, chars: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Extract font information from characters.

        Args:
            chars: List of character dictionaries

        Returns:
            List of unique font information
        """
        fonts = {}

        try:
            for char in chars:
                font_name = char.get('fontname', 'Unknown')
                font_size = char.get('size', 0)
                font_key = f"{font_name}_{font_size}"

                if font_key not in fonts:
                    fonts[font_key] = {
                        'name': font_name,
                        'size': float(font_size)
                    }

        except Exception:
            pass

        return list(fonts.values())

    def _extract_page_text(self, page, page_info: Dict[str, Any]) -> str:
        """
        Extract all text from a page using multiple strategies for maximum coverage.

        Uses a multi-strategy approach:
        1. pdfplumber extract_text() (default - best for standard PDFs)
        2. pdfplumber extract_text(layout=True) (better for multi-column)
        3. PyMuPDF get_text() (often catches text missed by pdfplumber)
        4. PyMuPDF blocks extraction (pre-clustered text blocks)
        5. Form fields and annotations (from PyMuPDF)

        Args:
            page: pdfplumber page object
            page_info: Page information dictionary

        Returns:
            Extracted text from the page (uses longest extraction)
        """
        extraction_strategies = []

        # Strategy 1: pdfplumber default
        try:
            text1 = page.extract_text()
            if text1:
                extraction_strategies.append(('pdfplumber_default', text1.strip()))
        except Exception as e:
            logger.debug(f"pdfplumber default extraction failed: {e}")

        # Strategy 2: pdfplumber with layout=True
        try:
            text2 = page.extract_text(layout=True)
            if text2:
                extraction_strategies.append(('pdfplumber_layout', text2.strip()))
        except Exception as e:
            logger.debug(f"pdfplumber layout extraction failed: {e}")

        # Strategy 3: pdfplumber with tight tolerance (better for dense text)
        try:
            text3 = page.extract_text(x_tolerance=1, y_tolerance=1)
            if text3:
                extraction_strategies.append(('pdfplumber_tight', text3.strip()))
        except Exception as e:
            logger.debug(f"pdfplumber tight extraction failed: {e}")

        # Strategy 4: PyMuPDF text extraction
        try:
            # Get the file path from page object
            # pdfplumber page doesn't have direct path access, need to reconstruct
            pdf_path = page.pdf.stream.name if hasattr(page.pdf, 'stream') else None

            if pdf_path:
                with fitz.open(pdf_path) as doc:
                    fitz_page = doc[page_info['index']]
                    text4 = fitz_page.get_text("text")
                    if text4:
                        extraction_strategies.append(('pymupdf_text', text4.strip()))
        except Exception as e:
            logger.debug(f"PyMuPDF text extraction failed: {e}")

        # Strategy 5: PyMuPDF blocks (pre-clustered text)
        try:
            if pdf_path:
                with fitz.open(pdf_path) as doc:
                    fitz_page = doc[page_info['index']]
                    blocks = fitz_page.get_text("blocks")
                    block_texts = []
                    for block in blocks:
                        if len(block) >= 5 and block[4].strip():
                            block_texts.append(block[4].strip())
                    if block_texts:
                        text5 = "\n".join(block_texts)
                        extraction_strategies.append(('pymupdf_blocks', text5))
        except Exception as e:
            logger.debug(f"PyMuPDF blocks extraction failed: {e}")

        # Choose the longest extraction (most complete)
        if extraction_strategies:
            best_strategy, best_text = max(extraction_strategies, key=lambda x: len(x[1]))
            char_count = len(best_text)
            logger.debug(f"Page {page_info['index']}: Best extraction strategy: {best_strategy} ({char_count} chars)")

            # Log if other strategies found significantly different amounts
            for strategy, text in extraction_strategies:
                if strategy != best_strategy:
                    diff_pct = abs(len(text) - char_count) / max(char_count, 1) * 100
                    if diff_pct > 10:  # More than 10% difference
                        logger.warning(
                            f"Page {page_info['index']}: {strategy} extracted {len(text)} chars "
                            f"vs {best_strategy} {char_count} chars ({diff_pct:.1f}% difference)"
                        )

            main_text = best_text
        else:
            logger.warning(f"Page {page_info['index']}: All extraction strategies failed")
            main_text = ""

        # Extract additional content: tables, form fields, annotations
        additional_parts = []

        # Extract text from tables if they weren't captured in main text
        if page_info.get('has_tables', False):
            for table_info in page_info.get('tables', []):
                table_text = self._format_table_text(table_info['data'])
                if table_text and table_text not in main_text:
                    additional_parts.append(f"\n[TABLE]\n{table_text}\n[/TABLE]")

        # Extract form fields (PyMuPDF)
        try:
            if pdf_path:
                form_text = self._extract_form_fields(pdf_path, page_info['index'])
                if form_text:
                    additional_parts.append(f"\n[FORM FIELDS]\n{form_text}\n[/FORM FIELDS]")
        except Exception as e:
            logger.debug(f"Form field extraction failed: {e}")

        # Extract annotations (PyMuPDF)
        try:
            if pdf_path:
                annot_text = self._extract_annotations(pdf_path, page_info['index'])
                if annot_text:
                    additional_parts.append(f"\n[ANNOTATIONS]\n{annot_text}\n[/ANNOTATIONS]")
        except Exception as e:
            logger.debug(f"Annotation extraction failed: {e}")

        # Combine all text
        all_parts = [main_text] + additional_parts
        final_text = "\n".join(part for part in all_parts if part)

        logger.info(f"Page {page_info['index']}: Total extracted text: {len(final_text)} chars")
        return final_text

    def _format_table_text(self, table_data: List[List[str]]) -> str:
        """
        Format table data as text.

        Args:
            table_data: List of rows (each row is a list of cells)

        Returns:
            Formatted table text
        """
        if not table_data:
            return ""

        rows = []
        for row in table_data:
            # Filter out None values and convert to strings
            cells = [str(cell).strip() if cell else "" for cell in row]
            rows.append(" | ".join(cells))

        return "\n".join(rows)

    def get_page_dimensions(self, file_path: str) -> Optional[Dict[str, float]]:
        """
        Get dimensions of the first page (useful for reconstruction).

        Args:
            file_path: Path to the PDF file

        Returns:
            Dictionary with width and height, or None if extraction fails
        """
        try:
            with pdfplumber.open(file_path) as pdf:
                if pdf.pages:
                    first_page = pdf.pages[0]
                    return {
                        'width': float(first_page.width),
                        'height': float(first_page.height)
                    }
        except Exception:
            pass

        return None

    def extract_images(self, file_path: str, output_dir: str) -> List[str]:
        """
        Extract images from the PDF (optional utility method).

        Args:
            file_path: Path to the PDF file
            output_dir: Directory to save extracted images

        Returns:
            List of paths to extracted images
        """
        image_paths = []

        try:
            import os
            from PIL import Image

            os.makedirs(output_dir, exist_ok=True)

            reader = PdfReader(file_path)
            for page_idx, page in enumerate(reader.pages):
                if '/XObject' in page['/Resources']:
                    xobjects = page['/Resources']['/XObject'].get_object()

                    for obj_idx, obj in enumerate(xobjects):
                        if xobjects[obj]['/Subtype'] == '/Image':
                            size = (xobjects[obj]['/Width'], xobjects[obj]['/Height'])
                            data = xobjects[obj].get_data()

                            image_path = os.path.join(
                                output_dir,
                                f"page_{page_idx}_image_{obj_idx}.png"
                            )

                            try:
                                img = Image.frombytes('RGB', size, data)
                                img.save(image_path)
                                image_paths.append(image_path)
                            except Exception:
                                pass

        except Exception:
            pass

        return image_paths

    def _extract_form_fields(self, file_path: str, page_idx: int) -> str:
        """
        Extract text from form fields on a specific page.

        Args:
            file_path: Path to the PDF file
            page_idx: Page index

        Returns:
            Formatted text from form fields
        """
        form_texts = []

        try:
            with fitz.open(file_path) as doc:
                page = doc[page_idx]

                # Extract form field widgets
                for widget in page.widgets():
                    if widget.field_value:
                        field_name = widget.field_name or f"field_{widget.field_type}"
                        field_value = str(widget.field_value).strip()
                        if field_value:
                            form_texts.append(f"{field_name}: {field_value}")

        except Exception as e:
            logger.debug(f"Form field extraction error on page {page_idx}: {e}")

        return "\n".join(form_texts)

    def _extract_annotations(self, file_path: str, page_idx: int) -> str:
        """
        Extract text from annotations (notes, comments) on a specific page.

        Args:
            file_path: Path to the PDF file
            page_idx: Page index

        Returns:
            Formatted text from annotations
        """
        annot_texts = []

        try:
            with fitz.open(file_path) as doc:
                page = doc[page_idx]

                # Extract annotations
                for annot in page.annots():
                    try:
                        info = annot.info
                        annot_content = info.get("content", "").strip()
                        annot_title = info.get("title", "Note").strip()

                        if annot_content:
                            annot_texts.append(f"[{annot_title}] {annot_content}")
                    except Exception:
                        pass

        except Exception as e:
            logger.debug(f"Annotation extraction error on page {page_idx}: {e}")

        return "\n".join(annot_texts)
