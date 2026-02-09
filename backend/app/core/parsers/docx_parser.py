"""
Word (DOCX) document parser.

This module provides functionality to parse DOCX files and extract
text content while preserving formatting and structure information.
"""

import os
from typing import Any, Dict, List, Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl
from docx.table import Table
from docx.text.paragraph import Paragraph

from .base_parser import BaseParser, ParsedContent


class DOCXParser(BaseParser):
    """
    Parser for Word DOCX files.

    Extracts text content from Word documents while preserving formatting,
    styles, and document structure needed for reconstruction.
    """

    def __init__(self):
        """Initialize the DOCX parser."""
        super().__init__()
        self.supported_extensions = ['.docx']

    def parse(self, file_path: str) -> ParsedContent:
        """
        Parse a DOCX file and extract content.

        Args:
            file_path: Path to the DOCX file

        Returns:
            ParsedContent containing extracted content and metadata

        Raises:
            FileNotFoundError: If the file does not exist
            ValueError: If the file is not a valid DOCX
            Exception: For other parsing errors
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        if not self.validate_file(file_path):
            raise ValueError(f"Invalid DOCX file: {file_path}")

        try:
            doc = Document(file_path)

            # Extract metadata
            metadata = self._extract_metadata(doc)

            # Extract structure information
            structure_info = self._extract_structure(doc)

            # Extract text content
            text_content = self._extract_text(doc, structure_info)

            # Add page count to metadata (DOCX doesn't have explicit pages)
            metadata['page_count'] = 1

            return ParsedContent(
                text_content=[text_content],  # DOCX is a single document
                metadata=metadata,
                file_type="docx",
                original_path=file_path,
                additional_data={'structure_info': structure_info}
            )

        except Exception as e:
            raise Exception(f"Error parsing DOCX file: {str(e)}")

    def _extract_metadata(self, doc: Document) -> Dict[str, Any]:
        """
        Extract metadata from the document.

        Args:
            doc: Document object

        Returns:
            Dictionary containing metadata
        """
        metadata = {}

        try:
            core_props = doc.core_properties
            metadata['title'] = core_props.title or ""
            metadata['author'] = core_props.author or ""
            metadata['subject'] = core_props.subject or ""
            metadata['keywords'] = core_props.keywords or ""
            metadata['comments'] = core_props.comments or ""
            metadata['category'] = core_props.category or ""
            metadata['created'] = str(core_props.created) if core_props.created else ""
            metadata['modified'] = str(core_props.modified) if core_props.modified else ""
            metadata['last_modified_by'] = core_props.last_modified_by or ""
        except Exception:
            # If metadata extraction fails, continue with empty metadata
            pass

        return metadata

    def _extract_structure(self, doc: Document) -> Dict[str, Any]:
        """
        Extract structural information from the document.

        Args:
            doc: Document object

        Returns:
            Dictionary containing structural information
        """
        structure = {
            'sections': [],
            'styles': {},
            'paragraphs': [],
            'tables': [],
            'headers': [],
            'footers': []
        }

        try:
            # Extract section information
            for sect_idx, section in enumerate(doc.sections):
                section_info = {
                    'index': sect_idx,
                    'start_type': str(section.start_type),
                    'page_width': section.page_width,
                    'page_height': section.page_height,
                    'left_margin': section.left_margin,
                    'right_margin': section.right_margin,
                    'top_margin': section.top_margin,
                    'bottom_margin': section.bottom_margin,
                }
                structure['sections'].append(section_info)

                # Extract headers and footers
                try:
                    if section.header:
                        header_text = self._extract_header_footer_text(section.header)
                        if header_text:
                            structure['headers'].append({
                                'section': sect_idx,
                                'text': header_text
                            })
                except Exception:
                    pass

                try:
                    if section.footer:
                        footer_text = self._extract_header_footer_text(section.footer)
                        if footer_text:
                            structure['footers'].append({
                                'section': sect_idx,
                                'text': footer_text
                            })
                except Exception:
                    pass

            # Extract paragraph information
            for para_idx, paragraph in enumerate(doc.paragraphs):
                para_info = self._extract_paragraph_info(paragraph, para_idx)
                structure['paragraphs'].append(para_info)

            # Extract table information
            for table_idx, table in enumerate(doc.tables):
                table_info = self._extract_table_info(table, table_idx)
                structure['tables'].append(table_info)

            # Extract available styles
            structure['styles'] = self._extract_style_info(doc)

        except Exception as e:
            # If structure extraction fails partially, continue with what we have
            pass

        return structure

    def _extract_header_footer_text(self, header_footer) -> str:
        """
        Extract text from header or footer.

        Args:
            header_footer: Header or footer object

        Returns:
            Extracted text
        """
        text_parts = []
        try:
            for paragraph in header_footer.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text.strip())
        except Exception:
            pass

        return "\n".join(text_parts)

    def _extract_paragraph_info(self, paragraph: Paragraph, para_idx: int) -> Dict[str, Any]:
        """
        Extract information about a paragraph.

        Args:
            paragraph: Paragraph object
            para_idx: Index of the paragraph

        Returns:
            Dictionary containing paragraph information
        """
        para_info = {
            'index': para_idx,
            'text': paragraph.text,
            'style': paragraph.style.name if paragraph.style else None,
            'alignment': str(paragraph.alignment) if paragraph.alignment else None,
            'runs': []
        }

        try:
            # Extract run-level formatting
            for run_idx, run in enumerate(paragraph.runs):
                run_info = {
                    'index': run_idx,
                    'text': run.text,
                    'bold': run.bold,
                    'italic': run.italic,
                    'underline': run.underline,
                    'strike': run.font.strike,
                    'font_name': run.font.name,
                    'font_size': run.font.size.pt if run.font.size else None,
                    'font_color': str(run.font.color.rgb) if run.font.color and run.font.color.rgb else None,
                    'highlight_color': str(run.font.highlight_color) if run.font.highlight_color else None
                }
                para_info['runs'].append(run_info)

        except Exception:
            pass

        return para_info

    def _extract_table_info(self, table: Table, table_idx: int) -> Dict[str, Any]:
        """
        Extract information from a table.

        Args:
            table: Table object
            table_idx: Index of the table

        Returns:
            Dictionary containing table information
        """
        table_info = {
            'index': table_idx,
            'rows': len(table.rows),
            'columns': len(table.columns),
            'cells': []
        }

        try:
            for row_idx, row in enumerate(table.rows):
                row_cells = []
                for col_idx, cell in enumerate(row.cells):
                    cell_info = {
                        'row': row_idx,
                        'col': col_idx,
                        'text': cell.text,
                        'paragraphs': []
                    }

                    # Extract paragraph information from cell
                    for para in cell.paragraphs:
                        if para.text.strip():
                            cell_info['paragraphs'].append({
                                'text': para.text,
                                'style': para.style.name if para.style else None
                            })

                    row_cells.append(cell_info)
                table_info['cells'].append(row_cells)

        except Exception:
            pass

        return table_info

    def _extract_style_info(self, doc: Document) -> Dict[str, Any]:
        """
        Extract available styles from the document.

        Args:
            doc: Document object

        Returns:
            Dictionary containing style information
        """
        styles = {}

        try:
            for style in doc.styles:
                try:
                    if style.name:
                        styles[style.name] = {
                            'type': str(style.type),
                            'builtin': style.builtin if hasattr(style, 'builtin') else False
                        }
                except Exception:
                    pass
        except Exception:
            pass

        return styles

    def _extract_text(self, doc: Document, structure_info: Dict[str, Any]) -> str:
        """
        Extract all text from the document.

        Args:
            doc: Document object
            structure_info: Structure information dictionary

        Returns:
            Extracted text from the document
        """
        text_parts = []

        try:
            # Extract headers
            if structure_info.get('headers'):
                for header in structure_info['headers']:
                    text_parts.append(f"[HEADER: {header['text']}]")

            # Extract body content (paragraphs and tables)
            for element in doc.element.body:
                if isinstance(element, CT_P):
                    # Paragraph
                    para = Paragraph(element, doc)
                    if para.text.strip():
                        text_parts.append(para.text.strip())

                elif isinstance(element, CT_Tbl):
                    # Table
                    table = Table(element, doc)
                    table_text = self._extract_table_text(table)
                    if table_text:
                        text_parts.append(f"\n[TABLE]\n{table_text}\n[/TABLE]")

            # Extract footers
            if structure_info.get('footers'):
                for footer in structure_info['footers']:
                    text_parts.append(f"[FOOTER: {footer['text']}]")

        except Exception:
            # Fallback: extract all paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text.strip())

        return "\n".join(text_parts)

    def _extract_table_text(self, table: Table) -> str:
        """
        Extract text from a table.

        Args:
            table: Table object

        Returns:
            Formatted table text
        """
        rows = []

        try:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows.append(" | ".join(cells))
        except Exception:
            pass

        return "\n".join(rows)

    def get_document_stats(self, file_path: str) -> Dict[str, int]:
        """
        Get statistics about the document.

        Args:
            file_path: Path to the DOCX file

        Returns:
            Dictionary with document statistics
        """
        stats = {
            'paragraphs': 0,
            'tables': 0,
            'images': 0,
            'sections': 0,
            'total_words': 0
        }

        try:
            doc = Document(file_path)
            stats['paragraphs'] = len(doc.paragraphs)
            stats['tables'] = len(doc.tables)
            stats['sections'] = len(doc.sections)

            # Count words
            total_words = 0
            for para in doc.paragraphs:
                total_words += len(para.text.split())
            stats['total_words'] = total_words

        except Exception:
            pass

        return stats
