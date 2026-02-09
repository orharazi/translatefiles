"""
Word (DOCX) document reconstructor.

This module provides functionality to reconstruct DOCX files with
translated text while preserving formatting and structure.
"""

import os
import re
from typing import Any, Dict, List, Optional

from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

from .base_reconstructor import BaseReconstructor


class DOCXReconstructor(BaseReconstructor):
    """
    Reconstructor for Word DOCX files.

    Creates new Word documents with translated text while maintaining
    original formatting, styles, and document structure.
    """

    def __init__(self):
        """Initialize the DOCX reconstructor."""
        super().__init__()
        self.supported_extensions = ['.docx']

    def reconstruct(
        self,
        translated_text: List[str],
        structure_info: Dict[str, Any],
        output_path: str,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        Reconstruct a DOCX file with translated text.

        Args:
            translated_text: List containing translated text (single item for DOCX)
            structure_info: Structural information from the parser
            output_path: Path where the reconstructed file should be saved
            metadata: Optional metadata to include

        Returns:
            Path to the reconstructed document

        Raises:
            ValueError: If the structure info is invalid
            Exception: For other reconstruction errors
        """
        if not self.validate_structure(structure_info):
            raise ValueError("Invalid structure information")

        if not translated_text:
            raise ValueError("No translated text provided")

        try:
            output_path = self.prepare_output_path(output_path)

            # Create new document
            doc = Document()

            # Set up sections with original dimensions
            self._setup_sections(doc, structure_info)

            # Parse translated text
            full_text = translated_text[0] if translated_text else ""

            # Process headers
            if structure_info.get('headers'):
                self._add_headers(doc, full_text, structure_info)

            # Process main content
            self._process_content(doc, full_text, structure_info)

            # Process footers
            if structure_info.get('footers'):
                self._add_footers(doc, full_text, structure_info)

            # Set metadata if provided
            if metadata:
                self._set_metadata(doc, metadata)

            # Save document
            doc.save(output_path)

            return output_path

        except Exception as e:
            raise Exception(f"Error reconstructing DOCX: {str(e)}")

    def _setup_sections(self, doc: Document, structure_info: Dict[str, Any]):
        """
        Set up document sections with original dimensions.

        Args:
            doc: Document object
            structure_info: Structural information
        """
        try:
            sections_info = structure_info.get('sections', [])

            if sections_info:
                # Configure first section
                section = doc.sections[0]
                first_section_info = sections_info[0]

                # Set page dimensions
                if 'page_width' in first_section_info:
                    section.page_width = first_section_info['page_width']
                if 'page_height' in first_section_info:
                    section.page_height = first_section_info['page_height']

                # Set margins
                if 'left_margin' in first_section_info:
                    section.left_margin = first_section_info['left_margin']
                if 'right_margin' in first_section_info:
                    section.right_margin = first_section_info['right_margin']
                if 'top_margin' in first_section_info:
                    section.top_margin = first_section_info['top_margin']
                if 'bottom_margin' in first_section_info:
                    section.bottom_margin = first_section_info['bottom_margin']

        except Exception:
            pass

    def _add_headers(
        self,
        doc: Document,
        full_text: str,
        structure_info: Dict[str, Any]
    ):
        """
        Add headers to the document.

        Args:
            doc: Document object
            full_text: Full translated text
            structure_info: Structural information
        """
        try:
            headers_info = structure_info.get('headers', [])

            for header_info in headers_info:
                section_idx = header_info.get('section', 0)

                # Extract translated header text
                header_text = self._extract_header_text(full_text)

                if header_text and section_idx < len(doc.sections):
                    section = doc.sections[section_idx]
                    header = section.header
                    if header.paragraphs:
                        header.paragraphs[0].text = header_text
                    else:
                        header.add_paragraph(header_text)

        except Exception:
            pass

    def _add_footers(
        self,
        doc: Document,
        full_text: str,
        structure_info: Dict[str, Any]
    ):
        """
        Add footers to the document.

        Args:
            doc: Document object
            full_text: Full translated text
            structure_info: Structural information
        """
        try:
            footers_info = structure_info.get('footers', [])

            for footer_info in footers_info:
                section_idx = footer_info.get('section', 0)

                # Extract translated footer text
                footer_text = self._extract_footer_text(full_text)

                if footer_text and section_idx < len(doc.sections):
                    section = doc.sections[section_idx]
                    footer = section.footer
                    if footer.paragraphs:
                        footer.paragraphs[0].text = footer_text
                    else:
                        footer.add_paragraph(footer_text)

        except Exception:
            pass

    def _extract_header_text(self, full_text: str) -> str:
        """
        Extract header text from full text.

        Args:
            full_text: Full translated text

        Returns:
            Header text or empty string
        """
        match = re.search(r'\[HEADER:\s*(.*?)\]', full_text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""

    def _extract_footer_text(self, full_text: str) -> str:
        """
        Extract footer text from full text.

        Args:
            full_text: Full translated text

        Returns:
            Footer text or empty string
        """
        match = re.search(r'\[FOOTER:\s*(.*?)\]', full_text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return ""

    def _process_content(
        self,
        doc: Document,
        full_text: str,
        structure_info: Dict[str, Any]
    ):
        """
        Process main document content.

        Args:
            doc: Document object
            full_text: Full translated text
            structure_info: Structural information
        """
        try:
            # Remove header and footer markers from text
            content_text = re.sub(r'\[HEADER:.*?\]', '', full_text, flags=re.DOTALL)
            content_text = re.sub(r'\[FOOTER:.*?\]', '', content_text, flags=re.DOTALL)

            # Split content by paragraphs and tables
            if '[TABLE]' in content_text:
                self._process_mixed_content(doc, content_text, structure_info)
            else:
                self._process_paragraphs(doc, content_text, structure_info)

        except Exception:
            # Fallback: add all text as paragraphs
            paragraphs = full_text.split('\n\n')
            for para_text in paragraphs:
                if para_text.strip():
                    doc.add_paragraph(para_text.strip())

    def _process_mixed_content(
        self,
        doc: Document,
        content_text: str,
        structure_info: Dict[str, Any]
    ):
        """
        Process content that contains both paragraphs and tables.

        Args:
            doc: Document object
            content_text: Content text
            structure_info: Structural information
        """
        parts = content_text.split('[TABLE]')
        para_idx = 0
        table_idx = 0

        for part in parts:
            if '[/TABLE]' in part:
                # Split into table and remaining text
                table_text, remaining = part.split('[/TABLE]', 1)

                # Add table
                if table_idx < len(structure_info.get('tables', [])):
                    table_info = structure_info['tables'][table_idx]
                    self._add_table(doc, table_text.strip(), table_info)
                else:
                    self._add_simple_table(doc, table_text.strip())

                table_idx += 1

                # Add remaining paragraphs
                if remaining.strip():
                    paras = remaining.strip().split('\n\n')
                    for para_text in paras:
                        if para_text.strip():
                            self._add_paragraph(
                                doc,
                                para_text.strip(),
                                structure_info,
                                para_idx
                            )
                            para_idx += 1
            else:
                # Regular paragraphs
                paras = part.strip().split('\n\n')
                for para_text in paras:
                    if para_text.strip():
                        self._add_paragraph(
                            doc,
                            para_text.strip(),
                            structure_info,
                            para_idx
                        )
                        para_idx += 1

    def _process_paragraphs(
        self,
        doc: Document,
        content_text: str,
        structure_info: Dict[str, Any]
    ):
        """
        Process paragraphs only.

        Args:
            doc: Document object
            content_text: Content text
            structure_info: Structural information
        """
        paragraphs_text = content_text.split('\n\n')

        for para_idx, para_text in enumerate(paragraphs_text):
            if para_text.strip():
                self._add_paragraph(doc, para_text.strip(), structure_info, para_idx)

    def _add_paragraph(
        self,
        doc: Document,
        para_text: str,
        structure_info: Dict[str, Any],
        para_idx: int
    ):
        """
        Add a paragraph with formatting.

        Args:
            doc: Document object
            para_text: Paragraph text
            structure_info: Structural information
            para_idx: Paragraph index
        """
        try:
            # Get paragraph info from structure
            paragraphs_info = structure_info.get('paragraphs', [])
            para_info = paragraphs_info[para_idx] if para_idx < len(
                paragraphs_info
            ) else {}

            # Add paragraph
            paragraph = doc.add_paragraph(para_text)

            # Apply style if available
            if para_info.get('style'):
                try:
                    paragraph.style = para_info['style']
                except Exception:
                    pass

            # Apply alignment
            if para_info.get('alignment'):
                try:
                    alignment_str = str(para_info['alignment'])
                    if 'CENTER' in alignment_str:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                    elif 'RIGHT' in alignment_str:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                    elif 'JUSTIFY' in alignment_str:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    else:
                        paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
                except Exception:
                    pass

            # Apply run formatting
            runs_info = para_info.get('runs', [])
            if runs_info and paragraph.runs:
                for run, run_info in zip(paragraph.runs, runs_info):
                    self._apply_run_formatting(run, run_info)

        except Exception:
            # Fallback: add simple paragraph
            doc.add_paragraph(para_text)

    def _apply_run_formatting(self, run, run_info: Dict[str, Any]):
        """
        Apply formatting to a run.

        Args:
            run: Run object
            run_info: Formatting information
        """
        try:
            if run_info.get('bold') is not None:
                run.bold = run_info['bold']

            if run_info.get('italic') is not None:
                run.italic = run_info['italic']

            if run_info.get('underline') is not None:
                run.underline = run_info['underline']

            if run_info.get('strike') is not None:
                run.font.strike = run_info['strike']

            if run_info.get('font_name'):
                run.font.name = run_info['font_name']

            if run_info.get('font_size'):
                run.font.size = Pt(run_info['font_size'])

            if run_info.get('font_color'):
                try:
                    # Parse RGB color
                    color_str = run_info['font_color'].strip('()')
                    if color_str:
                        r, g, b = map(int, color_str.split(','))
                        run.font.color.rgb = RGBColor(r, g, b)
                except Exception:
                    pass

        except Exception:
            pass

    def _add_table(
        self,
        doc: Document,
        table_text: str,
        table_info: Dict[str, Any]
    ):
        """
        Add a table with structure.

        Args:
            doc: Document object
            table_text: Table text
            table_info: Table structural information
        """
        try:
            rows = table_info.get('rows', 2)
            columns = table_info.get('columns', 2)

            # Parse table data
            table_data = self._parse_table_text(table_text, rows, columns)

            # Create table
            table = doc.add_table(rows=rows, cols=columns)
            table.style = 'Table Grid'

            # Fill table
            for row_idx in range(min(rows, len(table_data))):
                row = table.rows[row_idx]
                for col_idx in range(min(columns, len(table_data[row_idx]))):
                    cell = row.cells[col_idx]
                    cell.text = table_data[row_idx][col_idx]

                    # Apply cell formatting if available
                    cells_info = table_info.get('cells', [])
                    if row_idx < len(cells_info) and col_idx < len(cells_info[row_idx]):
                        cell_info = cells_info[row_idx][col_idx]
                        self._apply_cell_formatting(cell, cell_info)

        except Exception:
            # Fallback to simple table
            self._add_simple_table(doc, table_text)

    def _add_simple_table(self, doc: Document, table_text: str):
        """
        Add a simple table without structure information.

        Args:
            doc: Document object
            table_text: Table text
        """
        try:
            lines = [line.strip() for line in table_text.split('\n') if line.strip()]

            if not lines:
                return

            # Determine columns from first line
            first_row = [cell.strip() for cell in lines[0].split('|')]
            columns = len(first_row)
            rows = len(lines)

            # Create table
            table = doc.add_table(rows=rows, cols=columns)
            table.style = 'Table Grid'

            # Fill table
            for row_idx, line in enumerate(lines):
                cells = [cell.strip() for cell in line.split('|')]
                row = table.rows[row_idx]

                for col_idx in range(min(columns, len(cells))):
                    row.cells[col_idx].text = cells[col_idx]

        except Exception:
            pass

    def _parse_table_text(
        self,
        table_text: str,
        rows: int,
        columns: int
    ) -> List[List[str]]:
        """
        Parse table text into a 2D array.

        Args:
            table_text: Table text
            rows: Number of rows
            columns: Number of columns

        Returns:
            2D array of cell values
        """
        lines = table_text.strip().split('\n')
        table_data = []

        for line in lines[:rows]:
            cells = [cell.strip() for cell in line.split('|')]
            # Pad or trim to match column count
            if len(cells) < columns:
                cells.extend([''] * (columns - len(cells)))
            elif len(cells) > columns:
                cells = cells[:columns]
            table_data.append(cells)

        # Pad rows if needed
        while len(table_data) < rows:
            table_data.append([''] * columns)

        return table_data

    def _apply_cell_formatting(self, cell, cell_info: Dict[str, Any]):
        """
        Apply formatting to a table cell.

        Args:
            cell: Cell object
            cell_info: Cell formatting information
        """
        try:
            # Apply paragraph formatting to cell paragraphs
            paragraphs_info = cell_info.get('paragraphs', [])
            for para_idx, para_info in enumerate(paragraphs_info):
                if para_idx < len(cell.paragraphs):
                    para = cell.paragraphs[para_idx]
                    if para_info.get('style'):
                        try:
                            para.style = para_info['style']
                        except Exception:
                            pass
        except Exception:
            pass

    def _set_metadata(self, doc: Document, metadata: Dict[str, Any]):
        """
        Set document metadata.

        Args:
            doc: Document object
            metadata: Metadata dictionary
        """
        try:
            core_props = doc.core_properties

            if 'title' in metadata:
                core_props.title = metadata['title']
            if 'author' in metadata:
                core_props.author = metadata['author']
            if 'subject' in metadata:
                core_props.subject = metadata['subject']
            if 'keywords' in metadata:
                core_props.keywords = metadata['keywords']
            if 'comments' in metadata:
                core_props.comments = metadata['comments']
            if 'category' in metadata:
                core_props.category = metadata['category']

        except Exception:
            pass
