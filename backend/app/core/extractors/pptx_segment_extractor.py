"""
PPTX segment extractor for ID-based translation pipeline.

Extracts text from all shapes (text boxes, tables, notes) as individual segments
with unique IDs, enabling precise translation and in-place text replacement.
"""

import os
import logging
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Inches, Pt

from app.models.segment import (
    ExtractedSegment,
    ExtractionManifest,
    SegmentLocation,
    SegmentStyling,
    SegmentType,
    generate_segment_id
)

logger = logging.getLogger(__name__)


class PPTXSegmentExtractor:
    """
    Extracts segments from PPTX files with complete structure preservation.

    Each text box, paragraph, table cell, and notes section becomes a separate
    segment with unique ID, enabling granular translation and in-place replacement.
    """

    def __init__(self, job_id: str):
        """
        Initialize the PPTX segment extractor.

        Args:
            job_id: Job identifier for segment ID generation
        """
        self.job_id = job_id

    def extract(self, file_path: str) -> ExtractionManifest:
        """
        Extract segments from a PPTX file.

        Args:
            file_path: Path to PPTX file

        Returns:
            ExtractionManifest with all segments

        Raises:
            FileNotFoundError: If file doesn't exist
            Exception: For other extraction errors
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        logger.info(f"Starting PPTX segment extraction for job {self.job_id}: {file_path}")

        try:
            prs = Presentation(file_path)

            # Extract metadata
            metadata = self._extract_metadata(prs, file_path)

            # Extract all segments from all slides
            segments: List[ExtractedSegment] = []
            global_segment_index = 0

            for slide_idx, slide in enumerate(prs.slides):
                logger.info(f"Extracting from slide {slide_idx + 1}/{len(prs.slides)}")

                # Extract from shapes
                slide_segments = self._extract_slide_segments(
                    slide=slide,
                    slide_idx=slide_idx,
                    segment_index_start=global_segment_index
                )
                segments.extend(slide_segments)
                global_segment_index += len(slide_segments)

                # Extract notes if present
                if slide.has_notes_slide:
                    notes_segment = self._extract_notes_segment(
                        slide=slide,
                        slide_idx=slide_idx,
                        segment_index=global_segment_index
                    )
                    if notes_segment:
                        segments.append(notes_segment)
                        global_segment_index += 1

            # Calculate stats
            total_chars = sum(len(seg.text) for seg in segments)

            # Create manifest
            manifest = ExtractionManifest(
                job_id=self.job_id,
                segments=segments,
                total_segments=len(segments),
                total_chars=total_chars,
                file_type="pptx",
                original_metadata=metadata,
                extraction_timestamp=datetime.utcnow().isoformat() + "Z"
            )

            # Validate manifest
            is_valid, errors = manifest.validate()
            if not is_valid:
                logger.warning(f"Extraction validation warnings: {errors}")
            else:
                logger.info("Extraction validation passed successfully")

            logger.info(
                f"PPTX extraction complete: {len(segments)} segments, "
                f"{total_chars} characters, {len(prs.slides)} slides"
            )

            return manifest

        except Exception as e:
            logger.error(f"PPTX extraction failed for {self.job_id}: {e}", exc_info=True)
            raise Exception(f"Failed to extract segments from PPTX: {str(e)}")

    def _extract_metadata(self, prs: Presentation, file_path: str) -> Dict[str, Any]:
        """
        Extract metadata from the presentation.

        Args:
            prs: Presentation object
            file_path: Path to original file

        Returns:
            Dictionary containing metadata
        """
        metadata = {
            'original_path': file_path,
            'file_path': file_path,
            'slide_count': len(prs.slides),
            'slide_width': prs.slide_width,
            'slide_height': prs.slide_height
        }

        try:
            core_props = prs.core_properties
            metadata['title'] = core_props.title or ""
            metadata['author'] = core_props.author or ""
            metadata['subject'] = core_props.subject or ""
            metadata['created'] = str(core_props.created) if core_props.created else ""
            metadata['modified'] = str(core_props.modified) if core_props.modified else ""
            metadata['category'] = core_props.category or ""
            metadata['comments'] = core_props.comments or ""
        except Exception as e:
            logger.warning(f"Failed to extract metadata: {e}")

        return metadata

    def _extract_slide_segments(
        self,
        slide,
        slide_idx: int,
        segment_index_start: int
    ) -> List[ExtractedSegment]:
        """
        Extract all segments from a single slide.

        Args:
            slide: Slide object
            slide_idx: Slide index (0-based)
            segment_index_start: Starting global segment index

        Returns:
            List of extracted segments
        """
        segments = []
        segment_index = segment_index_start

        for shape_idx, shape in enumerate(slide.shapes):
            try:
                shape_segments = self._extract_shape_segments(
                    shape=shape,
                    slide_idx=slide_idx,
                    shape_idx=shape_idx,
                    segment_index_start=segment_index
                )
                segments.extend(shape_segments)
                segment_index += len(shape_segments)

            except Exception as e:
                logger.warning(
                    f"Failed to extract from shape {shape_idx} on slide {slide_idx}: {e}"
                )
                continue

        return segments

    def _extract_shape_segments(
        self,
        shape,
        slide_idx: int,
        shape_idx: int,
        segment_index_start: int
    ) -> List[ExtractedSegment]:
        """
        Extract segments from a single shape.

        Args:
            shape: Shape object
            slide_idx: Slide index
            shape_idx: Shape index
            segment_index_start: Starting segment index

        Returns:
            List of segments from this shape
        """
        segments = []

        # Handle tables
        if shape.shape_type == MSO_SHAPE_TYPE.TABLE:
            table_segments = self._extract_table_segments(
                table=shape.table,
                slide_idx=slide_idx,
                shape_idx=shape_idx,
                segment_index_start=segment_index_start
            )
            segments.extend(table_segments)

        # Handle grouped shapes (recursive)
        elif shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            group_segments = self._extract_group_segments(
                group_shape=shape,
                slide_idx=slide_idx,
                shape_idx=shape_idx,
                segment_index_start=segment_index_start
            )
            segments.extend(group_segments)

        # Handle text-containing shapes
        elif hasattr(shape, 'text_frame') and shape.has_text_frame:
            text_frame = shape.text_frame
            if text_frame.text.strip():
                # Extract paragraph-by-paragraph for better granularity
                para_segments = self._extract_paragraphs_from_text_frame(
                    text_frame=text_frame,
                    slide_idx=slide_idx,
                    shape_idx=shape_idx,
                    shape=shape,
                    segment_index_start=segment_index_start
                )
                segments.extend(para_segments)

        return segments

    def _extract_paragraphs_from_text_frame(
        self,
        text_frame,
        slide_idx: int,
        shape_idx: int,
        shape,
        segment_index_start: int
    ) -> List[ExtractedSegment]:
        """
        Extract segments from each paragraph in a text frame.

        Args:
            text_frame: TextFrame object
            slide_idx: Slide index
            shape_idx: Shape index
            shape: Parent shape (for metadata)
            segment_index_start: Starting segment index

        Returns:
            List of paragraph segments
        """
        segments = []

        for para_idx, paragraph in enumerate(text_frame.paragraphs):
            para_text = paragraph.text.strip()
            if not para_text:
                continue  # Skip empty paragraphs

            # Generate unique segment ID
            segment_id = generate_segment_id(
                self.job_id,
                slide_idx,
                segment_index_start + para_idx
            )

            # Extract styling from paragraph
            styling = self._extract_paragraph_styling(paragraph)

            # Determine segment type
            segment_type = self._determine_segment_type(paragraph, styling)

            # Create segment
            segment = ExtractedSegment(
                id=segment_id,
                text=para_text,
                location=SegmentLocation(
                    page_index=slide_idx,
                    x=float(shape.left),
                    y=float(shape.top),
                    width=float(shape.width),
                    height=float(shape.height),
                    container_type="text_frame",
                    z_index=shape_idx
                ),
                styling=styling,
                type=segment_type,
                order=segment_index_start + para_idx,
                parent_id=None,
                metadata={
                    'shape_index': shape_idx,
                    'paragraph_index': para_idx,
                    'shape_name': shape.name,
                    'shape_type': str(shape.shape_type),
                    'is_placeholder': shape.is_placeholder if hasattr(shape, 'is_placeholder') else False
                }
            )

            segments.append(segment)

        return segments

    def _extract_paragraph_styling(self, paragraph) -> SegmentStyling:
        """
        Extract styling information from a paragraph.

        Args:
            paragraph: Paragraph object

        Returns:
            SegmentStyling object
        """
        # Get styling from first run (representative)
        font_family = "Calibri"  # Default
        font_size = 18.0  # Default
        font_weight = "normal"
        font_style = "normal"
        color = "#000000"

        try:
            if paragraph.runs:
                first_run = paragraph.runs[0]
                if first_run.font.name:
                    font_family = first_run.font.name
                if first_run.font.size:
                    font_size = first_run.font.size.pt
                if first_run.font.bold:
                    font_weight = "bold"
                if first_run.font.italic:
                    font_style = "italic"

                # Extract color
                if first_run.font.color and first_run.font.color.rgb:
                    rgb = first_run.font.color.rgb
                    color = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

        except Exception as e:
            logger.debug(f"Failed to extract paragraph styling: {e}")

        # Get alignment
        alignment = "left"
        try:
            from pptx.enum.text import PP_ALIGN
            if paragraph.alignment == PP_ALIGN.CENTER:
                alignment = "center"
            elif paragraph.alignment == PP_ALIGN.RIGHT:
                alignment = "right"
            elif paragraph.alignment == PP_ALIGN.JUSTIFY:
                alignment = "justify"
        except Exception:
            pass

        return SegmentStyling(
            font_family=font_family,
            font_size=font_size,
            font_weight=font_weight,
            font_style=font_style,
            color=color,
            alignment=alignment,
            rtl=False,  # Will be set during translation
            line_height=None,
            letter_spacing=None
        )

    def _determine_segment_type(self, paragraph, styling: SegmentStyling) -> SegmentType:
        """
        Determine the type of segment based on styling and content.

        Args:
            paragraph: Paragraph object
            styling: Segment styling

        Returns:
            SegmentType enum value
        """
        # Check if it's a heading (large font, bold)
        if styling.font_size >= 24 or styling.font_weight == "bold":
            if len(paragraph.text) < 100:
                return SegmentType.HEADING

        # Check if it's a list item
        try:
            text_stripped = paragraph.text.strip()
            if paragraph.level > 0:  # Indented paragraph
                return SegmentType.LIST_ITEM
            if text_stripped and text_stripped[0] in ['•', '●', '○', '-', '–', '■']:
                return SegmentType.LIST_ITEM
        except Exception:
            pass

        # Default to paragraph
        return SegmentType.PARAGRAPH

    def _extract_table_segments(
        self,
        table,
        slide_idx: int,
        shape_idx: int,
        segment_index_start: int
    ) -> List[ExtractedSegment]:
        """
        Extract segments from table cells.

        Args:
            table: Table object
            slide_idx: Slide index
            shape_idx: Shape index
            segment_index_start: Starting segment index

        Returns:
            List of cell segments
        """
        segments = []
        segment_index = segment_index_start

        try:
            for row_idx, row in enumerate(table.rows):
                for col_idx, cell in enumerate(row.cells):
                    cell_text = cell.text.strip()
                    if not cell_text:
                        continue  # Skip empty cells

                    # Generate segment ID
                    segment_id = generate_segment_id(
                        self.job_id,
                        slide_idx,
                        segment_index
                    )

                    # Create segment
                    segment = ExtractedSegment(
                        id=segment_id,
                        text=cell_text,
                        location=SegmentLocation(
                            page_index=slide_idx,
                            x=0.0,  # Tables don't have individual cell positions
                            y=0.0,
                            width=0.0,
                            height=0.0,
                            container_type="table_cell",
                            z_index=shape_idx
                        ),
                        styling=SegmentStyling(
                            font_family="Calibri",
                            font_size=12.0,
                            font_weight="normal",
                            font_style="normal",
                            color="#000000",
                            alignment="left"
                        ),
                        type=SegmentType.TABLE_CELL,
                        order=segment_index,
                        parent_id=None,
                        metadata={
                            'shape_index': shape_idx,
                            'cell_row': row_idx,
                            'cell_col': col_idx,
                            'is_table_cell': True
                        }
                    )

                    segments.append(segment)
                    segment_index += 1

        except Exception as e:
            logger.warning(f"Failed to extract table on slide {slide_idx}: {e}")

        return segments

    def _extract_group_segments(
        self,
        group_shape,
        slide_idx: int,
        shape_idx: int,
        segment_index_start: int
    ) -> List[ExtractedSegment]:
        """
        Extract segments from grouped shapes (recursive).

        Args:
            group_shape: Group shape object
            slide_idx: Slide index
            shape_idx: Parent shape index
            segment_index_start: Starting segment index

        Returns:
            List of segments from grouped shapes
        """
        segments = []
        segment_index = segment_index_start

        try:
            for sub_shape_idx, sub_shape in enumerate(group_shape.shapes):
                # Recursively extract from sub-shapes
                sub_segments = self._extract_shape_segments(
                    shape=sub_shape,
                    slide_idx=slide_idx,
                    shape_idx=shape_idx,  # Keep parent shape index
                    segment_index_start=segment_index
                )
                segments.extend(sub_segments)
                segment_index += len(sub_segments)

        except Exception as e:
            logger.warning(f"Failed to extract grouped shapes on slide {slide_idx}: {e}")

        return segments

    def _extract_notes_segment(
        self,
        slide,
        slide_idx: int,
        segment_index: int
    ) -> Optional[ExtractedSegment]:
        """
        Extract segment from slide notes.

        Args:
            slide: Slide object
            slide_idx: Slide index
            segment_index: Segment index

        Returns:
            ExtractedSegment or None if no notes
        """
        try:
            notes_slide = slide.notes_slide
            if notes_slide.notes_text_frame:
                notes_text = notes_slide.notes_text_frame.text.strip()
                if notes_text:
                    segment_id = generate_segment_id(
                        self.job_id,
                        slide_idx,
                        segment_index
                    )

                    segment = ExtractedSegment(
                        id=segment_id,
                        text=notes_text,
                        location=SegmentLocation(
                            page_index=slide_idx,
                            x=0.0,
                            y=0.0,
                            width=0.0,
                            height=0.0,
                            container_type="notes",
                            z_index=9999  # Notes always last
                        ),
                        styling=SegmentStyling(
                            font_family="Calibri",
                            font_size=12.0
                        ),
                        type=SegmentType.NOTES,
                        order=segment_index,
                        parent_id=None,
                        metadata={'is_notes': True}
                    )

                    return segment

        except Exception as e:
            logger.warning(f"Failed to extract notes from slide {slide_idx}: {e}")

        return None


def extract_segments_from_pptx(file_path: str, job_id: str) -> ExtractionManifest:
    """
    Convenience function to extract segments from a PPTX file.

    Args:
        file_path: Path to PPTX file
        job_id: Job identifier

    Returns:
        ExtractionManifest with all extracted segments
    """
    extractor = PPTXSegmentExtractor(job_id=job_id)
    return extractor.extract(file_path)
