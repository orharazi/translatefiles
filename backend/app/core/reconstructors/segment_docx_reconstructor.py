"""
DOCX segment-based reconstructor.

Rebuilds DOCX files using segment ID → translation mapping,
preserving exact structure, formatting, and order.
"""

import os
import logging
from typing import Dict, Any, List
from collections import defaultdict

from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.models.segment import (
    ExtractionManifest,
    TranslatedSegment,
    SegmentType,
    ReconstructionPlan
)

logger = logging.getLogger(__name__)


class SegmentDOCXReconstructor:
    """
    Reconstructs DOCX files from translated segments.

    Uses segment IDs to match translations with original positions,
    ensuring perfect correspondence and structure preservation.
    """

    def __init__(self):
        """Initialize the segment DOCX reconstructor."""
        pass

    def reconstruct(
        self,
        plan: ReconstructionPlan,
        output_path: str
    ) -> str:
        """
        Reconstruct a DOCX file with translated segments.

        Args:
            plan: Reconstruction plan with manifest and translations
            output_path: Path for output file

        Returns:
            Path to reconstructed file

        Raises:
            ValueError: If plan is invalid
            Exception: For reconstruction errors
        """
        # Validate plan
        if plan.validate_ids:
            is_valid, errors = plan.validate()
            if not is_valid:
                raise ValueError(f"Invalid reconstruction plan: {errors}")

        logger.info(
            f"Starting DOCX reconstruction: {plan.original_manifest.total_segments} segments"
        )

        try:
            # Create translation lookup map
            translation_map = plan.get_translation_map()

            # Create new document
            doc = Document()

            # Setup page dimensions (use first section from metadata)
            self._setup_page_dimensions(doc, plan.original_manifest.original_metadata)

            # Group segments by type and order
            segments_by_type = self._group_segments_by_type(plan.original_manifest.segments)

            # Add headers
            if segments_by_type[SegmentType.HEADER]:
                self._add_headers(doc, segments_by_type[SegmentType.HEADER], translation_map)

            # Add main content (paragraphs, headings, tables)
            self._add_main_content(
                doc,
                segments_by_type,
                translation_map,
                plan.original_manifest
            )

            # Add footers
            if segments_by_type[SegmentType.FOOTER]:
                self._add_footers(doc, segments_by_type[SegmentType.FOOTER], translation_map)

            # Set document metadata
            self._set_metadata(doc, plan.original_manifest.original_metadata)

            # Save document
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            doc.save(output_path)

            logger.info(f"DOCX reconstruction complete: {output_path}")
            return output_path

        except Exception as e:
            logger.error(f"DOCX reconstruction failed: {e}", exc_info=True)
            raise Exception(f"Failed to reconstruct DOCX: {str(e)}")

    def _setup_page_dimensions(self, doc: Document, metadata: Dict[str, Any]):
        """
        Setup page dimensions from original document.

        Args:
            doc: New document
            metadata: Original metadata
        """
        try:
            # Default dimensions (8.5" x 11" with 1" margins)
            if doc.sections:
                section = doc.sections[0]
                # Keep default dimensions unless we have specific requirements
        except Exception as e:
            logger.warning(f"Failed to setup page dimensions: {e}")

    def _group_segments_by_type(
        self,
        segments: List[Any]
    ) -> Dict[SegmentType, List[Any]]:
        """
        Group segments by type while preserving order.

        Args:
            segments: List of ExtractedSegment objects

        Returns:
            Dictionary mapping SegmentType to list of segments
        """
        grouped = defaultdict(list)

        for segment in sorted(segments, key=lambda s: s.order):
            grouped[segment.type].append(segment)

        return grouped

    def _add_headers(
        self,
        doc: Document,
        header_segments: List[Any],
        translation_map: Dict[str, TranslatedSegment]
    ):
        """
        Add headers to document.

        Args:
            doc: Document object
            header_segments: List of header segments
            translation_map: Segment ID → TranslatedSegment mapping
        """
        try:
            if not doc.sections:
                return

            section = doc.sections[0]
            header = section.header

            for seg in header_segments:
                # Get translated text
                trans_seg = translation_map.get(seg.id)
                text = trans_seg.translated_text if trans_seg else seg.text

                # Add paragraph to header
                para = header.add_paragraph(text)

                # Apply styling
                self._apply_paragraph_styling(para, seg.styling)

        except Exception as e:
            logger.warning(f"Failed to add headers: {e}")

    def _add_footers(
        self,
        doc: Document,
        footer_segments: List[Any],
        translation_map: Dict[str, TranslatedSegment]
    ):
        """
        Add footers to document.

        Args:
            doc: Document object
            footer_segments: List of footer segments
            translation_map: Segment ID → TranslatedSegment mapping
        """
        try:
            if not doc.sections:
                return

            section = doc.sections[0]
            footer = section.footer

            for seg in footer_segments:
                # Get translated text
                trans_seg = translation_map.get(seg.id)
                text = trans_seg.translated_text if trans_seg else seg.text

                # Add paragraph to footer
                para = footer.add_paragraph(text)

                # Apply styling
                self._apply_paragraph_styling(para, seg.styling)

        except Exception as e:
            logger.warning(f"Failed to add footers: {e}")

    def _add_main_content(
        self,
        doc: Document,
        segments_by_type: Dict[SegmentType, List[Any]],
        translation_map: Dict[str, TranslatedSegment],
        manifest: ExtractionManifest
    ):
        """
        Add main document content in correct order.

        Args:
            doc: Document object
            segments_by_type: Segments grouped by type
            translation_map: Segment ID → TranslatedSegment mapping
            manifest: Original manifest
        """
        # Get all non-header/footer segments in original order
        main_segments = []

        for seg in sorted(manifest.segments, key=lambda s: s.order):
            if seg.type not in [SegmentType.HEADER, SegmentType.FOOTER]:
                main_segments.append(seg)

        # Group table cells by table
        table_segments_by_table = defaultdict(list)
        non_table_segments = []

        for seg in main_segments:
            if seg.type == SegmentType.TABLE_CELL:
                table_idx = seg.metadata.get('table_idx', 0)
                table_segments_by_table[table_idx].append(seg)
            else:
                non_table_segments.append(seg)

        # Process segments in order, inserting tables at correct position
        last_table_idx = -1

        for seg in non_table_segments:
            # Check if there are table segments before this segment
            element_idx = seg.metadata.get('element_idx', 0)

            # Add any tables that should come before this paragraph
            for table_idx in sorted(table_segments_by_table.keys()):
                if last_table_idx < table_idx < element_idx:
                    self._add_table(
                        doc,
                        table_segments_by_table[table_idx],
                        translation_map
                    )
                    last_table_idx = table_idx

            # Add paragraph/heading/list item
            self._add_paragraph(doc, seg, translation_map)

        # Add any remaining tables
        for table_idx in sorted(table_segments_by_table.keys()):
            if table_idx > last_table_idx:
                self._add_table(
                    doc,
                    table_segments_by_type[table_idx],
                    translation_map
                )

    def _add_paragraph(
        self,
        doc: Document,
        segment: Any,
        translation_map: Dict[str, TranslatedSegment]
    ):
        """
        Add a paragraph/heading/list item.

        Args:
            doc: Document object
            segment: ExtractedSegment
            translation_map: Segment ID → TranslatedSegment mapping
        """
        try:
            # Get translated text
            trans_seg = translation_map.get(segment.id)
            text = trans_seg.translated_text if trans_seg else segment.text

            # Add paragraph
            para = doc.add_paragraph(text)

            # Apply style
            style_name = segment.metadata.get('style_name')
            if style_name:
                try:
                    para.style = style_name
                except Exception:
                    pass

            # Apply styling
            self._apply_paragraph_styling(para, segment.styling)

        except Exception as e:
            logger.warning(f"Failed to add paragraph {segment.id}: {e}")

    def _add_table(
        self,
        doc: Document,
        table_segments: List[Any],
        translation_map: Dict[str, TranslatedSegment]
    ):
        """
        Reconstruct a table from cell segments.

        Args:
            doc: Document object
            table_segments: List of table cell segments
            translation_map: Segment ID → TranslatedSegment mapping
        """
        try:
            if not table_segments:
                return

            # Determine table dimensions
            max_row = max(seg.metadata.get('row', 0) for seg in table_segments) + 1
            max_col = max(seg.metadata.get('col', 0) for seg in table_segments) + 1

            # Create table
            table = doc.add_table(rows=max_row, cols=max_col)
            table.style = 'Table Grid'

            # Fill cells
            for seg in table_segments:
                row_idx = seg.metadata.get('row', 0)
                col_idx = seg.metadata.get('col', 0)

                # Get translated text
                trans_seg = translation_map.get(seg.id)
                text = trans_seg.translated_text if trans_seg else seg.text

                # Set cell text
                cell = table.rows[row_idx].cells[col_idx]
                cell.text = text

        except Exception as e:
            logger.warning(f"Failed to add table: {e}")

    def _apply_paragraph_styling(self, para, styling):
        """
        Apply styling to a paragraph.

        Args:
            para: Paragraph object
            styling: SegmentStyling object
        """
        try:
            # Apply alignment
            alignment_map = {
                'left': WD_ALIGN_PARAGRAPH.LEFT,
                'center': WD_ALIGN_PARAGRAPH.CENTER,
                'right': WD_ALIGN_PARAGRAPH.RIGHT,
                'justify': WD_ALIGN_PARAGRAPH.JUSTIFY
            }
            para.alignment = alignment_map.get(styling.alignment, WD_ALIGN_PARAGRAPH.LEFT)

            # Apply run formatting to first run
            if para.runs:
                run = para.runs[0]

                if styling.font_family:
                    run.font.name = styling.font_family

                if styling.font_size:
                    run.font.size = Pt(styling.font_size)

                if styling.font_weight == 'bold':
                    run.font.bold = True

                if styling.font_style == 'italic':
                    run.font.italic = True

                if styling.color and styling.color.startswith('#'):
                    try:
                        # Parse hex color
                        hex_color = styling.color.lstrip('#')
                        r = int(hex_color[0:2], 16)
                        g = int(hex_color[2:4], 16)
                        b = int(hex_color[4:6], 16)
                        run.font.color.rgb = RGBColor(r, g, b)
                    except Exception:
                        pass

        except Exception as e:
            logger.warning(f"Failed to apply paragraph styling: {e}")

    def _set_metadata(self, doc: Document, metadata: Dict[str, Any]):
        """
        Set document metadata.

        Args:
            doc: Document object
            metadata: Metadata dictionary
        """
        try:
            core_props = doc.core_properties

            if 'title' in metadata and metadata['title']:
                core_props.title = metadata['title']
            if 'author' in metadata and metadata['author']:
                core_props.author = metadata['author']
            if 'subject' in metadata and metadata['subject']:
                core_props.subject = metadata['subject']

        except Exception as e:
            logger.warning(f"Failed to set metadata: {e}")
