"""
PPTX segment-based reconstructor.

Rebuilds PPTX files using segment ID → translation mapping with in-place
text replacement, preserving all animations, themes, and formatting.
"""

import os
import logging
import shutil
from typing import Dict, Any, Optional
from collections import defaultdict

from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE

from app.models.segment import (
    ExtractionManifest,
    TranslatedSegment,
    SegmentStatus,
    ReconstructionPlan
)

logger = logging.getLogger(__name__)


class SegmentPPTXReconstructor:
    """
    Reconstructs PPTX files from translated segments using in-place replacement.

    Opens the original presentation, replaces text using segment IDs,
    and saves as new file. This preserves all animations, transitions,
    master slides, themes, and embedded objects.
    """

    def __init__(self):
        """Initialize the segment PPTX reconstructor."""
        pass

    def reconstruct(
        self,
        plan: ReconstructionPlan,
        output_path: str
    ) -> str:
        """
        Reconstruct a PPTX file with translated segments.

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
            f"Starting PPTX reconstruction: {plan.original_manifest.total_segments} segments, "
            f"{len(prs.slides) if (prs := self._load_presentation(plan)) else 0} slides"
        )

        try:
            # Get original file path from metadata
            original_file_path = plan.original_manifest.original_metadata.get('original_path')
            if not original_file_path or not os.path.exists(original_file_path):
                raise ValueError(
                    f"Original file not found: {original_file_path}. "
                    "In-place replacement requires original file path in metadata."
                )

            # Open original presentation
            prs = Presentation(original_file_path)
            logger.info(f"Opened original presentation: {original_file_path}")

            # Create translation lookup map
            translation_map = plan.get_translation_map()

            # Group segments by slide for efficient processing
            segments_by_slide = self._group_segments_by_slide(
                plan.original_manifest.segments
            )

            # Statistics tracking
            total_replaced = 0
            total_failed = 0
            total_skipped = 0

            # Process each slide
            for slide_idx in sorted(segments_by_slide.keys()):
                if slide_idx >= len(prs.slides):
                    logger.warning(f"Slide {slide_idx} not found in presentation")
                    continue

                slide = prs.slides[slide_idx]
                slide_segments = segments_by_slide[slide_idx]

                logger.info(
                    f"Processing slide {slide_idx + 1}/{len(prs.slides)}: "
                    f"{len(slide_segments)} segments"
                )

                # Replace text in each segment
                for segment in sorted(slide_segments, key=lambda s: s.order):
                    translation = translation_map.get(segment.id)

                    if not translation:
                        logger.warning(f"No translation found for segment {segment.id}")
                        total_skipped += 1
                        continue

                    if translation.status == SegmentStatus.FAILED:
                        logger.warning(f"Translation failed for segment {segment.id}")
                        total_failed += 1
                        continue

                    if not translation.translated_text or not translation.translated_text.strip():
                        logger.warning(f"Empty translation for segment {segment.id}")
                        total_skipped += 1
                        continue

                    # Replace text based on segment metadata
                    success = self._replace_segment_text(
                        slide=slide,
                        segment=segment,
                        translated_text=translation.translated_text
                    )

                    if success:
                        total_replaced += 1
                    else:
                        total_failed += 1

            # Save reconstructed presentation
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            prs.save(output_path)

            logger.info(
                f"PPTX reconstruction complete: {output_path} - "
                f"replaced: {total_replaced}, failed: {total_failed}, skipped: {total_skipped}"
            )

            return output_path

        except Exception as e:
            logger.error(f"PPTX reconstruction failed: {e}", exc_info=True)
            raise Exception(f"Failed to reconstruct PPTX: {str(e)}")

    def _load_presentation(self, plan: ReconstructionPlan) -> Optional[Presentation]:
        """Helper to load presentation for validation."""
        try:
            original_file_path = plan.original_manifest.original_metadata.get('original_path')
            if original_file_path and os.path.exists(original_file_path):
                return Presentation(original_file_path)
        except Exception:
            pass
        return None

    def _group_segments_by_slide(
        self,
        segments: list
    ) -> Dict[int, list]:
        """
        Group segments by slide index.

        Args:
            segments: List of ExtractedSegment objects

        Returns:
            Dictionary mapping slide_index to list of segments
        """
        grouped = defaultdict(list)

        for segment in segments:
            slide_idx = segment.location.page_index
            grouped[slide_idx].append(segment)

        return grouped

    def _replace_segment_text(
        self,
        slide,
        segment: Any,
        translated_text: str
    ) -> bool:
        """
        Replace text for a single segment.

        Args:
            slide: Slide object
            segment: ExtractedSegment with location metadata
            translated_text: Translated text to insert

        Returns:
            True if replacement succeeded, False otherwise
        """
        try:
            metadata = segment.metadata

            # Handle notes
            if metadata.get('is_notes'):
                return self._replace_notes_text(slide, translated_text)

            # Handle table cells
            if metadata.get('is_table_cell'):
                return self._replace_table_cell_text(
                    slide=slide,
                    segment=segment,
                    translated_text=translated_text
                )

            # Handle regular shapes (text frames, paragraphs)
            return self._replace_shape_paragraph_text(
                slide=slide,
                segment=segment,
                translated_text=translated_text
            )

        except Exception as e:
            logger.error(
                f"Failed to replace text for segment {segment.id}: {e}",
                exc_info=True
            )
            return False

    def _replace_shape_paragraph_text(
        self,
        slide,
        segment: Any,
        translated_text: str
    ) -> bool:
        """
        Replace text in a shape's paragraph.

        Args:
            slide: Slide object
            segment: ExtractedSegment
            translated_text: Translated text

        Returns:
            True if successful
        """
        try:
            shape_idx = segment.metadata.get('shape_index')
            para_idx = segment.metadata.get('paragraph_index')

            if shape_idx is None or para_idx is None:
                logger.warning(f"Missing shape/paragraph index for segment {segment.id}")
                return False

            # Get shape by index
            if shape_idx >= len(slide.shapes):
                logger.warning(
                    f"Shape index {shape_idx} out of range (slide has {len(slide.shapes)} shapes)"
                )
                return False

            shape = slide.shapes[shape_idx]

            # Verify shape has text frame
            if not hasattr(shape, 'text_frame') or not shape.has_text_frame:
                logger.warning(f"Shape {shape_idx} does not have text frame")
                return False

            text_frame = shape.text_frame

            # Verify paragraph exists
            if para_idx >= len(text_frame.paragraphs):
                logger.warning(
                    f"Paragraph index {para_idx} out of range "
                    f"(text frame has {len(text_frame.paragraphs)} paragraphs)"
                )
                return False

            paragraph = text_frame.paragraphs[para_idx]

            # Replace text while preserving formatting
            # Strategy: Keep first run's formatting, clear others
            if paragraph.runs:
                # Store original formatting from first run
                first_run = paragraph.runs[0]

                # Clear text from all runs except first
                for run in paragraph.runs[1:]:
                    run.text = ""

                # Set translated text in first run (preserves formatting)
                first_run.text = translated_text

            else:
                # No existing runs - just set paragraph text
                paragraph.text = translated_text

            logger.debug(
                f"✓ Replaced text in slide {segment.location.page_index}, "
                f"shape {shape_idx}, paragraph {para_idx}"
            )

            return True

        except Exception as e:
            logger.error(f"Failed to replace shape paragraph text: {e}", exc_info=True)
            return False

    def _replace_table_cell_text(
        self,
        slide,
        segment: Any,
        translated_text: str
    ) -> bool:
        """
        Replace text in a table cell.

        Args:
            slide: Slide object
            segment: ExtractedSegment
            translated_text: Translated text

        Returns:
            True if successful
        """
        try:
            shape_idx = segment.metadata.get('shape_index')
            cell_row = segment.metadata.get('cell_row')
            cell_col = segment.metadata.get('cell_col')

            if shape_idx is None or cell_row is None or cell_col is None:
                logger.warning(f"Missing table cell coordinates for segment {segment.id}")
                return False

            # Get shape by index
            if shape_idx >= len(slide.shapes):
                logger.warning(
                    f"Shape index {shape_idx} out of range (slide has {len(slide.shapes)} shapes)"
                )
                return False

            shape = slide.shapes[shape_idx]

            # Verify it's a table
            if shape.shape_type != MSO_SHAPE_TYPE.TABLE:
                logger.warning(f"Shape {shape_idx} is not a table")
                return False

            table = shape.table

            # Verify cell coordinates
            if cell_row >= len(table.rows) or cell_col >= len(table.columns):
                logger.warning(
                    f"Cell coordinates ({cell_row}, {cell_col}) out of range "
                    f"(table size: {len(table.rows)} x {len(table.columns)})"
                )
                return False

            # Replace cell text (preserves cell formatting)
            cell = table.cell(cell_row, cell_col)
            cell.text = translated_text

            logger.debug(
                f"✓ Replaced text in table cell ({cell_row}, {cell_col}) "
                f"on slide {segment.location.page_index}"
            )

            return True

        except Exception as e:
            logger.error(f"Failed to replace table cell text: {e}", exc_info=True)
            return False

    def _replace_notes_text(
        self,
        slide,
        translated_text: str
    ) -> bool:
        """
        Replace slide notes text.

        Args:
            slide: Slide object
            translated_text: Translated notes text

        Returns:
            True if successful
        """
        try:
            if not slide.has_notes_slide:
                logger.warning("Slide does not have notes slide")
                return False

            notes_slide = slide.notes_slide
            if not notes_slide.notes_text_frame:
                logger.warning("Notes slide does not have text frame")
                return False

            # Replace notes text
            notes_slide.notes_text_frame.text = translated_text

            logger.debug("✓ Replaced notes text")

            return True

        except Exception as e:
            logger.error(f"Failed to replace notes text: {e}", exc_info=True)
            return False


def reconstruct_pptx_from_segments(
    plan: ReconstructionPlan,
    output_path: str
) -> str:
    """
    Convenience function to reconstruct PPTX from translated segments.

    Args:
        plan: Reconstruction plan
        output_path: Output file path

    Returns:
        Path to reconstructed file
    """
    reconstructor = SegmentPPTXReconstructor()
    return reconstructor.reconstruct(plan, output_path)
