"""
PowerPoint (PPTX) document parser.

This module provides functionality to parse PPTX files and extract
text content while preserving layout and formatting information.
"""

import os
from typing import Any, Dict, List, Optional

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Inches, Pt

from .base_parser import BaseParser, ParsedContent


class PPTXParser(BaseParser):
    """
    Parser for PowerPoint PPTX files.

    Extracts text content from slides while preserving layout information,
    themes, and formatting details needed for reconstruction.
    """

    def __init__(self):
        """Initialize the PPTX parser."""
        super().__init__()
        self.supported_extensions = ['.pptx']

    def parse(self, file_path: str) -> ParsedContent:
        """
        Parse a PPTX file and extract content.

        Args:
            file_path: Path to the PPTX file

        Returns:
            ParsedContent containing extracted content and metadata

        Raises:
            FileNotFoundError: If the file does not exist
            ValueError: If the file is not a valid PPTX
            Exception: For other parsing errors
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        if not self.validate_file(file_path):
            raise ValueError(f"Invalid PPTX file: {file_path}")

        try:
            prs = Presentation(file_path)

            # Extract metadata
            metadata = self._extract_metadata(prs)

            # Extract structure information
            structure_info = self._extract_structure(prs)

            # Extract text content from all slides
            text_content = []
            for slide_idx, slide in enumerate(prs.slides):
                slide_text = self._extract_slide_text(slide, slide_idx, structure_info)
                text_content.append(slide_text)

            # Add structure info to metadata
            metadata['page_count'] = len(prs.slides)

            return ParsedContent(
                text_content=text_content,
                metadata=metadata,
                file_type="pptx",
                original_path=file_path,
                additional_data={'structure_info': structure_info}
            )

        except Exception as e:
            raise Exception(f"Error parsing PPTX file: {str(e)}")

    def _extract_metadata(self, prs: Presentation) -> Dict[str, Any]:
        """
        Extract metadata from the presentation.

        Args:
            prs: Presentation object

        Returns:
            Dictionary containing metadata
        """
        metadata = {}

        try:
            core_props = prs.core_properties
            metadata['title'] = core_props.title or ""
            metadata['author'] = core_props.author or ""
            metadata['subject'] = core_props.subject or ""
            metadata['created'] = str(core_props.created) if core_props.created else ""
            metadata['modified'] = str(core_props.modified) if core_props.modified else ""
            metadata['category'] = core_props.category or ""
            metadata['comments'] = core_props.comments or ""
        except Exception:
            # If metadata extraction fails, continue with empty metadata
            pass

        return metadata

    def _extract_structure(self, prs: Presentation) -> Dict[str, Any]:
        """
        Extract structural information from the presentation.

        Args:
            prs: Presentation object

        Returns:
            Dictionary containing structural information
        """
        structure = {
            'slide_width': prs.slide_width,
            'slide_height': prs.slide_height,
            'slides': []
        }

        for slide_idx, slide in enumerate(prs.slides):
            slide_info = {
                'index': slide_idx,
                'layout_name': slide.slide_layout.name,
                'shapes': []
            }

            # Extract shape information
            for shape_idx, shape in enumerate(slide.shapes):
                shape_info = self._extract_shape_info(shape, shape_idx)
                if shape_info:
                    slide_info['shapes'].append(shape_info)

            # Extract notes
            if slide.has_notes_slide:
                notes_text = ""
                try:
                    notes_slide = slide.notes_slide
                    if notes_slide.notes_text_frame:
                        notes_text = notes_slide.notes_text_frame.text
                except Exception:
                    pass
                slide_info['notes'] = notes_text

            structure['slides'].append(slide_info)

        return structure

    def _extract_shape_info(self, shape, shape_idx: int) -> Optional[Dict[str, Any]]:
        """
        Extract information about a shape.

        Args:
            shape: Shape object
            shape_idx: Index of the shape

        Returns:
            Dictionary containing shape information, or None if not applicable
        """
        try:
            shape_info = {
                'index': shape_idx,
                'type': str(shape.shape_type),
                'name': shape.name,
                'left': shape.left,
                'top': shape.top,
                'width': shape.width,
                'height': shape.height
            }

            # Check if shape has text
            if hasattr(shape, 'text_frame') and shape.has_text_frame:
                shape_info['has_text'] = True
                shape_info['text'] = shape.text
                shape_info['paragraphs'] = self._extract_paragraph_info(shape.text_frame)
            else:
                shape_info['has_text'] = False

            # Handle tables
            if shape.shape_type == MSO_SHAPE_TYPE.TABLE:
                shape_info['is_table'] = True
                shape_info['table_info'] = self._extract_table_info(shape.table)
            else:
                shape_info['is_table'] = False

            # Handle pictures
            if shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                shape_info['is_picture'] = True
            else:
                shape_info['is_picture'] = False

            # Handle groups
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                shape_info['is_group'] = True
            else:
                shape_info['is_group'] = False

            return shape_info

        except Exception:
            return None

    def _extract_paragraph_info(self, text_frame) -> List[Dict[str, Any]]:
        """
        Extract formatting information from paragraphs.

        Args:
            text_frame: TextFrame object

        Returns:
            List of paragraph information dictionaries
        """
        paragraphs = []

        try:
            for para in text_frame.paragraphs:
                para_info = {
                    'text': para.text,
                    'level': para.level,
                    'alignment': str(para.alignment) if para.alignment else None,
                    'runs': []
                }

                # Extract run-level formatting
                for run in para.runs:
                    run_info = {
                        'text': run.text,
                        'bold': run.font.bold,
                        'italic': run.font.italic,
                        'underline': run.font.underline,
                        'font_name': run.font.name,
                        'font_size': run.font.size.pt if run.font.size else None
                    }
                    para_info['runs'].append(run_info)

                paragraphs.append(para_info)

        except Exception:
            pass

        return paragraphs

    def _extract_table_info(self, table) -> Dict[str, Any]:
        """
        Extract information from a table.

        Args:
            table: Table object

        Returns:
            Dictionary containing table information
        """
        table_info = {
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
                        'text': cell.text
                    }
                    row_cells.append(cell_info)
                table_info['cells'].append(row_cells)
        except Exception:
            pass

        return table_info

    def _extract_slide_text(self, slide, slide_idx: int, structure_info: Dict[str, Any]) -> str:
        """
        Extract all text from a slide.

        Args:
            slide: Slide object
            slide_idx: Index of the slide
            structure_info: Structure information dictionary

        Returns:
            Concatenated text from the slide
        """
        text_parts = []

        # Extract text from all shapes
        for shape in slide.shapes:
            if hasattr(shape, 'text') and shape.text.strip():
                text_parts.append(shape.text.strip())

            # Handle tables separately
            if shape.shape_type == MSO_SHAPE_TYPE.TABLE:
                table_text = self._extract_table_text(shape.table)
                if table_text:
                    text_parts.append(table_text)

        # Add notes if available
        if slide.has_notes_slide:
            try:
                notes_slide = slide.notes_slide
                if notes_slide.notes_text_frame:
                    notes_text = notes_slide.notes_text_frame.text.strip()
                    if notes_text:
                        text_parts.append(f"[NOTES: {notes_text}]")
            except Exception:
                pass

        return "\n".join(text_parts)

    def _extract_table_text(self, table) -> str:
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
            return "\n".join(rows)
        except Exception:
            return ""
