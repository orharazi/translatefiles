"""
PowerPoint (PPTX) document reconstructor.

This module provides functionality to reconstruct PPTX files with
translated text while preserving layout and formatting.
"""

import os
from typing import Any, Dict, List, Optional

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Inches, Pt

from .base_reconstructor import BaseReconstructor, ReconstructedFile


class PPTXReconstructor(BaseReconstructor):
    """
    Reconstructor for PowerPoint PPTX files.

    Creates new presentations with translated text while maintaining
    original layouts, themes, and formatting as much as possible.
    """

    def __init__(self):
        """Initialize the PPTX reconstructor."""
        super().__init__()
        self.supported_types = ['.pptx', 'pptx']

    def reconstruct(
        self,
        translated_content: List[str],
        original_metadata: Dict[str, Any],
        output_path: str
    ) -> ReconstructedFile:
        """
        Reconstruct a PPTX file with translated text.

        Args:
            translated_content: List of translated text for each slide
            original_metadata: Metadata from the original parsed file (includes structure_info)
            output_path: Path where the reconstructed file should be saved

        Returns:
            ReconstructedFile object with output file information

        Raises:
            ValueError: If the structure info is invalid
            Exception: For other reconstruction errors
        """
        # Extract structure info from metadata
        structure_info = original_metadata.get('additional_data', {}).get('structure_info', {})

        if not self.validate_metadata(original_metadata) or not structure_info:
            raise ValueError("Invalid metadata or missing structure information")

        if len(translated_content) != len(structure_info.get('slides', [])):
            raise ValueError(
                f"Mismatch: {len(translated_content)} translated texts "
                f"but {len(structure_info.get('slides', []))} slides in structure"
            )

        try:
            self.ensure_output_directory(output_path)

            # Create new presentation
            prs = Presentation()

            # Set slide dimensions
            if 'slide_width' in structure_info:
                prs.slide_width = structure_info['slide_width']
            if 'slide_height' in structure_info:
                prs.slide_height = structure_info['slide_height']

            # Process each slide
            for slide_idx, (slide_text, slide_info) in enumerate(
                zip(translated_content, structure_info['slides'])
            ):
                self._reconstruct_slide(prs, slide_text, slide_info, slide_idx)

            # Set metadata if provided
            self._set_metadata(prs, original_metadata)

            # Save presentation
            prs.save(output_path)

            # Return reconstructed file info
            return ReconstructedFile(
                output_path=output_path,
                file_type='pptx',
                file_size=self.get_file_size(output_path),
                metadata={'slides_count': len(structure_info.get('slides', []))}
            )

        except Exception as e:
            raise Exception(f"Error reconstructing PPTX: {str(e)}")

    def _reconstruct_slide(
        self,
        prs: Presentation,
        slide_text: str,
        slide_info: Dict[str, Any],
        slide_idx: int
    ):
        """
        Reconstruct a single slide.

        Args:
            prs: Presentation object
            slide_text: Translated text for the slide
            slide_info: Structural information for the slide
            slide_idx: Index of the slide
        """
        try:
            # Parse the slide text to separate content
            text_segments = self._parse_slide_text(slide_text, slide_info)

            # Add slide with blank layout
            slide_layout = prs.slide_layouts[6]  # Blank layout
            slide = prs.slides.add_slide(slide_layout)

            # Reconstruct shapes
            shape_idx = 0
            for shape_info in slide_info.get('shapes', []):
                if shape_info.get('has_text', False):
                    # Get translated text for this shape
                    if shape_idx < len(text_segments):
                        translated_shape_text = text_segments[shape_idx]
                        shape_idx += 1
                    else:
                        translated_shape_text = ""

                    # Add text box with original dimensions and position
                    self._add_text_shape(slide, shape_info, translated_shape_text)

                elif shape_info.get('is_table', False):
                    # Reconstruct table
                    if shape_idx < len(text_segments):
                        table_text = text_segments[shape_idx]
                        shape_idx += 1
                    else:
                        table_text = ""

                    self._add_table(slide, shape_info, table_text)

            # Add notes if available
            if 'notes' in slide_info and slide_info['notes']:
                notes_text = self._extract_notes_from_text(slide_text)
                if notes_text:
                    self._add_notes(slide, notes_text)

        except Exception as e:
            # If slide reconstruction fails, add a blank slide with error message
            slide_layout = prs.slide_layouts[5]  # Title only layout
            slide = prs.slides.add_slide(slide_layout)
            if slide.shapes.title:
                slide.shapes.title.text = f"Slide {slide_idx + 1} (Translation Error)"

    def _parse_slide_text(
        self,
        slide_text: str,
        slide_info: Dict[str, Any]
    ) -> List[str]:
        """
        Parse translated slide text into segments for each shape.

        Args:
            slide_text: Translated text for the entire slide
            slide_info: Structural information for the slide

        Returns:
            List of text segments, one per shape
        """
        # Split by double newlines to separate shapes
        segments = [s.strip() for s in slide_text.split('\n\n') if s.strip()]

        # Filter out notes sections
        segments = [s for s in segments if not s.startswith('[NOTES:')]

        # Filter out table markers
        segments = [s.replace('[TABLE]', '').replace('[/TABLE]', '').strip()
                   for s in segments]

        return segments

    def _add_text_shape(
        self,
        slide,
        shape_info: Dict[str, Any],
        text: str
    ):
        """
        Add a text shape to the slide.

        Args:
            slide: Slide object
            shape_info: Information about the shape
            text: Text content for the shape
        """
        try:
            # Add text box with original position and size
            left = shape_info.get('left', Inches(1))
            top = shape_info.get('top', Inches(1))
            width = shape_info.get('width', Inches(5))
            height = shape_info.get('height', Inches(1))

            textbox = slide.shapes.add_textbox(left, top, width, height)
            text_frame = textbox.text_frame

            # Set text
            text_frame.text = text

            # Apply paragraph formatting if available
            paragraphs_info = shape_info.get('paragraphs', [])
            if paragraphs_info and text_frame.paragraphs:
                self._apply_paragraph_formatting(
                    text_frame.paragraphs[0],
                    paragraphs_info[0] if paragraphs_info else {}
                )

        except Exception:
            # If shape creation fails, skip it
            pass

    def _apply_paragraph_formatting(
        self,
        paragraph,
        para_info: Dict[str, Any]
    ):
        """
        Apply formatting to a paragraph.

        Args:
            paragraph: Paragraph object
            para_info: Formatting information
        """
        try:
            # Set alignment
            if 'alignment' in para_info and para_info['alignment']:
                try:
                    from pptx.enum.text import PP_ALIGN
                    alignment_map = {
                        'PP_ALIGN.CENTER': PP_ALIGN.CENTER,
                        'PP_ALIGN.LEFT': PP_ALIGN.LEFT,
                        'PP_ALIGN.RIGHT': PP_ALIGN.RIGHT,
                    }
                    alignment_str = str(para_info['alignment'])
                    if alignment_str in alignment_map:
                        paragraph.alignment = alignment_map[alignment_str]
                except Exception:
                    pass

            # Set level
            if 'level' in para_info:
                paragraph.level = para_info['level']

            # Apply run formatting
            runs_info = para_info.get('runs', [])
            if runs_info and paragraph.runs:
                for run, run_info in zip(paragraph.runs, runs_info):
                    self._apply_run_formatting(run, run_info)

        except Exception:
            pass

    def _apply_run_formatting(self, run, run_info: Dict[str, Any]):
        """
        Apply formatting to a run.

        Args:
            run: Run object
            run_info: Formatting information
        """
        try:
            if run_info.get('bold') is not None:
                run.font.bold = run_info['bold']

            if run_info.get('italic') is not None:
                run.font.italic = run_info['italic']

            if run_info.get('underline') is not None:
                run.font.underline = run_info['underline']

            if run_info.get('font_name'):
                run.font.name = run_info['font_name']

            if run_info.get('font_size'):
                run.font.size = Pt(run_info['font_size'])

        except Exception:
            pass

    def _add_table(
        self,
        slide,
        shape_info: Dict[str, Any],
        table_text: str
    ):
        """
        Add a table to the slide.

        Args:
            slide: Slide object
            shape_info: Information about the table
            table_text: Translated table text
        """
        try:
            table_info = shape_info.get('table_info', {})
            rows = table_info.get('rows', 2)
            columns = table_info.get('columns', 2)

            # Parse table text
            table_data = self._parse_table_text(table_text, rows, columns)

            # Add table with original position and size
            left = shape_info.get('left', Inches(1))
            top = shape_info.get('top', Inches(1))
            width = shape_info.get('width', Inches(5))
            height = shape_info.get('height', Inches(2))

            table = slide.shapes.add_table(rows, columns, left, top, width, height).table

            # Fill table with data
            for row_idx in range(min(rows, len(table_data))):
                for col_idx in range(min(columns, len(table_data[row_idx]))):
                    cell = table.cell(row_idx, col_idx)
                    cell.text = table_data[row_idx][col_idx]

        except Exception:
            # If table creation fails, add as text box
            try:
                left = shape_info.get('left', Inches(1))
                top = shape_info.get('top', Inches(1))
                width = shape_info.get('width', Inches(5))
                height = shape_info.get('height', Inches(2))

                textbox = slide.shapes.add_textbox(left, top, width, height)
                textbox.text_frame.text = table_text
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
            table_text: Table text with rows separated by newlines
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

    def _extract_notes_from_text(self, slide_text: str) -> str:
        """
        Extract notes text from slide text.

        Args:
            slide_text: Full slide text

        Returns:
            Notes text or empty string
        """
        import re
        notes_match = re.search(r'\[NOTES:\s*(.*?)\]', slide_text, re.DOTALL)
        if notes_match:
            return notes_match.group(1).strip()
        return ""

    def _add_notes(self, slide, notes_text: str):
        """
        Add notes to a slide.

        Args:
            slide: Slide object
            notes_text: Notes text
        """
        try:
            notes_slide = slide.notes_slide
            notes_slide.notes_text_frame.text = notes_text
        except Exception:
            pass

    def _set_metadata(self, prs: Presentation, metadata: Dict[str, Any]):
        """
        Set presentation metadata.

        Args:
            prs: Presentation object
            metadata: Metadata dictionary
        """
        try:
            core_props = prs.core_properties

            if 'title' in metadata:
                core_props.title = metadata['title']
            if 'author' in metadata:
                core_props.author = metadata['author']
            if 'subject' in metadata:
                core_props.subject = metadata['subject']
            if 'comments' in metadata:
                core_props.comments = metadata['comments']
            if 'category' in metadata:
                core_props.category = metadata['category']

        except Exception:
            pass
