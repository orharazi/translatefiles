"""
DOCX segment extractor for ID-based translation pipeline.

Extracts paragraphs, headings, tables, etc. as individual segments
with unique IDs, enabling per-paragraph translation and exact reconstruction.
"""

import os
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from docx import Document
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl
from docx.table import Table
from docx.text.paragraph import Paragraph

from app.models.segment import (
    ExtractedSegment,
    ExtractionManifest,
    SegmentLocation,
    SegmentStyling,
    SegmentType,
    generate_segment_id
)

logger = logging.getLogger(__name__)


class DOCXSegmentExtractor:
    """
    Extracts segments from DOCX files with structure preservation.

    Each paragraph, table cell, header, and footer becomes a separate
    segment with unique ID, enabling granular translation and reconstruction.
    """

    def __init__(self):
        """Initialize the DOCX segment extractor."""
        pass

    def extract(self, file_path: str, job_id: str) -> ExtractionManifest:
        """
        Extract segments from a DOCX file.

        Args:
            file_path: Path to DOCX file
            job_id: Job identifier

        Returns:
            ExtractionManifest with all segments

        Raises:
            FileNotFoundError: If file doesn't exist
            Exception: For other extraction errors
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        logger.info(f"Starting DOCX segment extraction: {file_path}")

        try:
            doc = Document(file_path)

            # Extract metadata
            metadata = self._extract_metadata(doc)

            # Extract all segments
            segments: List[ExtractedSegment] = []
            segment_index = 0

            # Extract headers (page 0, before main content)
            for section_idx, section in enumerate(doc.sections):
                try:
                    if section.header:
                        header_segments = self._extract_header_footer_segments(
                            section.header,
                            job_id=job_id,
                            page_index=0,
                            segment_index_start=segment_index,
                            segment_type=SegmentType.HEADER,
                            section_idx=section_idx
                        )
                        segments.extend(header_segments)
                        segment_index += len(header_segments)
                except Exception as e:
                    logger.warning(f"Failed to extract header from section {section_idx}: {e}")

            # Extract main body content
            for element_idx, element in enumerate(doc.element.body):
                if isinstance(element, CT_P):
                    # Paragraph
                    para = Paragraph(element, doc)
                    if para.text.strip():
                        segment = self._extract_paragraph_segment(
                            para,
                            job_id=job_id,
                            page_index=0,  # DOCX doesn't have explicit pages
                            segment_index=segment_index,
                            element_idx=element_idx
                        )
                        segments.append(segment)
                        segment_index += 1

                elif isinstance(element, CT_Tbl):
                    # Table
                    table = Table(element, doc)
                    table_segments = self._extract_table_segments(
                        table,
                        job_id=job_id,
                        page_index=0,
                        segment_index_start=segment_index,
                        table_idx=element_idx
                    )
                    segments.extend(table_segments)
                    segment_index += len(table_segments)

            # Extract footers (page 0, after main content)
            for section_idx, section in enumerate(doc.sections):
                try:
                    if section.footer:
                        footer_segments = self._extract_header_footer_segments(
                            section.footer,
                            job_id=job_id,
                            page_index=0,
                            segment_index_start=segment_index,
                            segment_type=SegmentType.FOOTER,
                            section_idx=section_idx
                        )
                        segments.extend(footer_segments)
                        segment_index += len(footer_segments)
                except Exception as e:
                    logger.warning(f"Failed to extract footer from section {section_idx}: {e}")

            # Calculate stats
            total_chars = sum(len(seg.text) for seg in segments)

            # Create manifest
            manifest = ExtractionManifest(
                job_id=job_id,
                segments=segments,
                total_segments=len(segments),
                total_chars=total_chars,
                file_type="docx",
                original_metadata=metadata,
                extraction_timestamp=datetime.utcnow().isoformat()
            )

            # Validate manifest
            is_valid, errors = manifest.validate()
            if not is_valid:
                logger.warning(f"Manifest validation warnings: {errors}")

            logger.info(
                f"DOCX extraction complete: {len(segments)} segments, "
                f"{total_chars} chars"
            )

            return manifest

        except Exception as e:
            logger.error(f"DOCX extraction failed: {e}", exc_info=True)
            raise Exception(f"Failed to extract segments from DOCX: {str(e)}")

    def _extract_metadata(self, doc: Document) -> Dict[str, Any]:
        """Extract metadata from document."""
        metadata = {}

        try:
            core_props = doc.core_properties
            metadata['title'] = core_props.title or ""
            metadata['author'] = core_props.author or ""
            metadata['subject'] = core_props.subject or ""
            metadata['created'] = str(core_props.created) if core_props.created else ""
            metadata['modified'] = str(core_props.modified) if core_props.modified else ""
        except Exception:
            pass

        return metadata

    def _extract_paragraph_segment(
        self,
        paragraph: Paragraph,
        job_id: str,
        page_index: int,
        segment_index: int,
        element_idx: int
    ) -> ExtractedSegment:
        """
        Extract a paragraph as a segment.

        Args:
            paragraph: Paragraph object
            job_id: Job identifier
            page_index: Page index (always 0 for DOCX)
            segment_index: Global segment index
            element_idx: Element index in body

        Returns:
            ExtractedSegment
        """
        # Generate segment ID
        seg_id = generate_segment_id(job_id, page_index, segment_index)

        # Determine segment type from style
        segment_type = SegmentType.PARAGRAPH
        style_name = paragraph.style.name if paragraph.style else ""

        if style_name and 'Heading' in style_name:
            segment_type = SegmentType.HEADING
        elif style_name and 'List' in style_name:
            segment_type = SegmentType.LIST_ITEM

        # Extract styling information
        styling = self._extract_paragraph_styling(paragraph)

        # Create location (Y position based on element order)
        location = SegmentLocation(
            page_index=page_index,
            x=0,
            y=float(element_idx * 20),  # Approximate vertical position
            width=600,  # Default width
            height=20,  # Default height
            container_type="paragraph",
            z_index=0
        )

        # Create segment
        segment = ExtractedSegment(
            id=seg_id,
            text=paragraph.text,
            location=location,
            styling=styling,
            type=segment_type,
            order=segment_index,
            metadata={
                'element_idx': element_idx,
                'style_name': style_name,
                'original_order': segment_index
            }
        )

        return segment

    def _extract_paragraph_styling(self, paragraph: Paragraph) -> SegmentStyling:
        """
        Extract styling from a paragraph.

        Args:
            paragraph: Paragraph object

        Returns:
            SegmentStyling
        """
        styling = SegmentStyling()

        try:
            # Get style from first run if available
            if paragraph.runs and len(paragraph.runs) > 0:
                run = paragraph.runs[0]

                if run.font.name:
                    styling.font_family = run.font.name

                if run.font.size:
                    styling.font_size = run.font.size.pt

                if run.bold:
                    styling.font_weight = "bold"

                if run.italic:
                    styling.font_style = "italic"

                if run.font.color and run.font.color.rgb:
                    rgb = run.font.color.rgb
                    styling.color = f"#{rgb[0]:02x}{rgb[1]:02x}{rgb[2]:02x}"

            # Get alignment
            alignment_map = {
                None: "left",
                0: "left",
                1: "center",
                2: "right",
                3: "justify"
            }
            alignment_val = paragraph.alignment.value if paragraph.alignment else None
            styling.alignment = alignment_map.get(alignment_val, "left")

        except Exception:
            pass

        return styling

    def _extract_table_segments(
        self,
        table: Table,
        job_id: str,
        page_index: int,
        segment_index_start: int,
        table_idx: int
    ) -> List[ExtractedSegment]:
        """
        Extract table cells as individual segments.

        Args:
            table: Table object
            job_id: Job identifier
            page_index: Page index
            segment_index_start: Starting segment index
            table_idx: Table index in document

        Returns:
            List of segments (one per non-empty cell)
        """
        segments = []
        segment_idx = segment_index_start

        for row_idx, row in enumerate(table.rows):
            for col_idx, cell in enumerate(row.cells):
                cell_text = cell.text.strip()
                if cell_text:
                    # Generate segment ID
                    seg_id = generate_segment_id(job_id, page_index, segment_idx)

                    # Create styling
                    styling = SegmentStyling(
                        font_family="Calibri",
                        font_size=11.0,
                        alignment="left"
                    )

                    # Create location
                    location = SegmentLocation(
                        page_index=page_index,
                        x=float(col_idx * 100),
                        y=float(table_idx * 100 + row_idx * 20),
                        width=100,
                        height=20,
                        container_type="table_cell",
                        z_index=0
                    )

                    # Create segment
                    segment = ExtractedSegment(
                        id=seg_id,
                        text=cell_text,
                        location=location,
                        styling=styling,
                        type=SegmentType.TABLE_CELL,
                        order=segment_idx,
                        metadata={
                            'table_idx': table_idx,
                            'row': row_idx,
                            'col': col_idx,
                            'original_order': segment_idx
                        }
                    )

                    segments.append(segment)
                    segment_idx += 1

        return segments

    def _extract_header_footer_segments(
        self,
        header_footer,
        job_id: str,
        page_index: int,
        segment_index_start: int,
        segment_type: SegmentType,
        section_idx: int
    ) -> List[ExtractedSegment]:
        """
        Extract header/footer paragraphs as segments.

        Args:
            header_footer: Header or footer object
            job_id: Job identifier
            page_index: Page index
            segment_index_start: Starting segment index
            segment_type: HEADER or FOOTER
            section_idx: Section index

        Returns:
            List of segments
        """
        segments = []
        segment_idx = segment_index_start

        try:
            for para_idx, paragraph in enumerate(header_footer.paragraphs):
                if paragraph.text.strip():
                    # Generate segment ID
                    seg_id = generate_segment_id(job_id, page_index, segment_idx)

                    # Extract styling
                    styling = self._extract_paragraph_styling(paragraph)

                    # Create location
                    y_offset = -50 if segment_type == SegmentType.HEADER else 750
                    location = SegmentLocation(
                        page_index=page_index,
                        x=0,
                        y=float(y_offset + para_idx * 15),
                        width=600,
                        height=15,
                        container_type=segment_type.value,
                        z_index=1 if segment_type == SegmentType.HEADER else 2
                    )

                    # Create segment
                    segment = ExtractedSegment(
                        id=seg_id,
                        text=paragraph.text,
                        location=location,
                        styling=styling,
                        type=segment_type,
                        order=segment_idx,
                        metadata={
                            'section_idx': section_idx,
                            'para_idx': para_idx,
                            'original_order': segment_idx
                        }
                    )

                    segments.append(segment)
                    segment_idx += 1

        except Exception as e:
            logger.warning(f"Failed to extract {segment_type.value}: {e}")

        return segments
