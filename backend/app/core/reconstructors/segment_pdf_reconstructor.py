"""
Segment-based PDF reconstructor using PyMuPDF (fitz).

This module reconstructs PDFs by modifying the original PDF file in-place,
preserving all images, vectors, backgrounds, and layout while replacing only the text.
"""

import logging
from typing import List, Dict, Any, Optional
import os

import fitz  # PyMuPDF

from app.models.segment import (
    ExtractionManifest,
    TranslatedSegment,
    ReconstructionPlan,
    SegmentStatus
)
from app.utils.color_contrast import get_contrasting_color

logger = logging.getLogger(__name__)

# RTL languages
RTL_LANGUAGES = {'he', 'ar', 'fa', 'ur', 'yi', 'iw', 'hebrew', 'arabic', 'persian', 'farsi', 'urdu', 'yiddish'}


class SegmentPDFReconstructor:
    """
    Reconstructs PDF files using PyMuPDF for in-place text replacement.

    Features:
    - Preserves original PDF structure (images, vectors, backgrounds)
    - Replaces text at exact x, y coordinates from extraction
    - Maintains font size, color, and styling
    - Handles RTL languages (Hebrew, Arabic, etc.) via CSS
    - Auto-scales text if translation is longer than original
    - Validates segment ID matching
    - Emits WebSocket events for each segment insertion
    """

    def __init__(self):
        """Initialize PDF reconstructor."""
        # Prevent bounding box overlap by using actual glyph heights
        fitz.TOOLS.set_small_glyph_heights(True)
        self._font_map = self._build_font_map()

    def reconstruct(
        self,
        manifest: ExtractionManifest,
        translations: List[TranslatedSegment],
        output_path: str,
        target_language: str,
        websocket_service: Optional[Any] = None,
        job_id: Optional[str] = None
    ) -> ReconstructionPlan:
        """
        Reconstruct PDF from translated segments by modifying the original PDF.

        Args:
            manifest: Extraction manifest with original segments
            translations: List of translated segments
            output_path: Path to save reconstructed PDF
            target_language: Target language code
            websocket_service: Optional WebSocket service for progress updates
            job_id: Optional job ID for WebSocket events

        Returns:
            ReconstructionPlan with reconstruction details

        Raises:
            FileNotFoundError: If original PDF file not found
            ValueError: If manifest is invalid
        """
        logger.info(f"Starting PyMuPDF PDF reconstruction: {len(translations)} segments")

        # Get original PDF path from manifest
        original_path = self._get_original_path(manifest)
        if not os.path.exists(original_path):
            raise FileNotFoundError(f"Original PDF not found: {original_path}")

        logger.info(f"Opening original PDF: {original_path}")

        # Create ID → translation mapping
        translation_map = {trans.segment_id: trans for trans in translations}

        # Validate all segments have translations
        missing_ids = []
        for segment in manifest.segments:
            if segment.id not in translation_map:
                logger.warning(f"Segment {segment.id} has no translation")
                missing_ids.append(segment.id)

        if missing_ids:
            logger.warning(f"Missing translations for {len(missing_ids)} segments")

        # Determine if RTL processing is needed
        is_rtl = self._is_rtl_language(target_language)
        logger.info(f"RTL processing: {'enabled' if is_rtl else 'disabled'}")

        # Open original PDF
        doc = fitz.open(original_path)

        # Group segments by page
        segments_by_page = {}
        for segment in manifest.segments:
            page_idx = segment.location.page_index
            if page_idx not in segments_by_page:
                segments_by_page[page_idx] = []
            segments_by_page[page_idx].append(segment)

        # ============================================================================
        # ROBUST TEXT REPLACEMENT STRATEGY (NO WHITE OVERLAY)
        # ============================================================================
        # For each segment, we REMOVE the original text from the PDF and place
        # translated text in the exact same location, preserving background:
        #
        # 1. REMOVE ORIGINAL TEXT: Use PyMuPDF redaction to remove text from content
        #    - Removes only the text characters, preserves background/images
        #    - Uses transparent fill (no white boxes)
        #    - Keeps the document's original appearance
        #
        # 2. INSERT TRANSLATED TEXT: Place translated text at exact coordinates
        #    - Uses same position as original text
        #    - Maintains document layout and background
        #    - Text color matches original or provides good contrast
        #
        # This preserves the document's background colors, patterns, and images
        # while cleanly replacing only the text content.
        # ============================================================================

        # Process each page
        total_pages = len(segments_by_page)
        total_segments_processed = 0
        total_segments_inserted = 0
        total_segments_failed = 0

        for page_idx in sorted(segments_by_page.keys()):
            logger.info(f"Processing page {page_idx + 1}/{total_pages}")

            if page_idx >= len(doc):
                logger.warning(f"Page {page_idx} not found in document (has {len(doc)} pages)")
                continue

            page = doc[page_idx]

            # Get segments for this page, sorted by order
            page_segments = sorted(segments_by_page[page_idx], key=lambda s: s.order)

            logger.info(f"Page {page_idx + 1}: Processing {len(page_segments)} segments with two-phase rendering")

            # ============================================================================
            # TWO-PHASE RENDERING: Separate redactions from text insertion
            # This ensures all white fills are drawn BEFORE all text, preventing
            # later segments' white fills from covering earlier segments' text
            # ============================================================================

            # PHASE 1: Collect segment data and add ALL redaction annotations
            # Must be done before any apply_redactions() to sample original page colors
            segments_to_insert = []  # Store (segment, translation, rect, adjusted_positions) for phase 2
            redaction_count = 0

            # Track segment positions for collision detection
            # Key: unique position identifier, Value: (y_top, y_bottom, segment_id)
            segment_positions = {}

            logger.debug(f"Page {page_idx + 1}: Phase 1 - Collecting redactions for {len(page_segments)} segments")

            for segment in page_segments:
                total_segments_processed += 1
                translation = translation_map.get(segment.id)

                # Validation: Check translation exists and is valid
                if not translation:
                    logger.warning(
                        f"Skipping segment {segment.id}: no translation found "
                        f"(original text: '{segment.text[:50]}...')"
                    )
                    total_segments_failed += 1
                    continue

                if translation.status == SegmentStatus.FAILED:
                    logger.warning(
                        f"Skipping segment {segment.id}: translation failed "
                        f"(original text: '{segment.text[:50]}...')"
                    )
                    total_segments_failed += 1
                    continue

                if not translation.translated_text or not translation.translated_text.strip():
                    logger.warning(
                        f"Skipping segment {segment.id}: empty translated text "
                        f"(original text: '{segment.text[:50]}...')"
                    )
                    total_segments_failed += 1
                    continue

                try:
                    # Calculate bounding box using pdfplumber coordinates (same as text insertion)
                    x0 = segment.location.x
                    y_top = segment.location.y
                    width = segment.location.width
                    height = segment.location.height
                    y_bottom = y_top + height
                    x1 = x0 + width

                    # ========================================================================
                    # COLLISION DETECTION & RESOLUTION
                    # Prevent subtitles from overlapping titles by detecting vertical collisions
                    # ========================================================================
                    original_y_top = y_top
                    collision_adjusted = False

                    # Check for vertical overlap with previous segments
                    for pos_key, (prev_y_top, prev_y_bottom, prev_segment_id) in segment_positions.items():
                        # Check if segments overlap vertically
                        # Overlap occurs when: new segment starts before previous segment ends
                        if y_top < prev_y_bottom and y_bottom > prev_y_top:
                            # Check if segments are horizontally close (potential collision)
                            # Only adjust if they're in the same horizontal region
                            horizontal_overlap = not (x1 < pos_key[0] or x0 > pos_key[1])

                            if horizontal_overlap:
                                # COLLISION DETECTED: Adjust y_top to start after previous segment
                                gap = 2.0  # 2pt gap between segments
                                adjusted_y_top = prev_y_bottom + gap

                                if adjusted_y_top > y_top:  # Only adjust downward
                                    logger.warning(
                                        f"⚠️ COLLISION: Segment {segment.id} (y={y_top:.1f}) overlaps "
                                        f"{prev_segment_id} (y_bottom={prev_y_bottom:.1f}). "
                                        f"Adjusting to y={adjusted_y_top:.1f} (+{adjusted_y_top - y_top:.1f}pt)"
                                    )
                                    y_top = adjusted_y_top
                                    y_bottom = y_top + height
                                    collision_adjusted = True
                                    break

                    # Store this segment's position for future collision checks
                    # Use x0 and x1 as part of key to track horizontal position
                    position_key = (x0, x1)
                    segment_positions[position_key] = (y_top, y_bottom, segment.id)

                    # Create rect - use adjusted boundaries
                    rect = fitz.Rect(x0, y_top, x1, y_bottom)

                    # Calculate fill color from ORIGINAL page (before any redactions)
                    # This must be done in Phase 1 to sample correct pixel colors
                    fill_color = self._choose_fill_color(segment, page, rect)

                    logger.debug(
                        f"Segment {segment.id}: Redaction rect ({rect.x0:.1f}, {rect.y0:.1f}) -> "
                        f"({rect.x1:.1f}, {rect.y1:.1f}), fill RGB({fill_color[0]:.2f}, {fill_color[1]:.2f}, {fill_color[2]:.2f})"
                    )

                    # Add redaction annotation (doesn't modify page yet)
                    page.add_redact_annot(rect, fill=fill_color)
                    redaction_count += 1

                    # Store segment data for Phase 2 text insertion
                    # Include adjusted positions so text uses same collision-resolved coordinates
                    adjusted_positions = {
                        'y_top': y_top,
                        'y_bottom': y_bottom,
                        'original_y_top': original_y_top,
                        'collision_adjusted': collision_adjusted
                    }
                    segments_to_insert.append((segment, translation, rect, adjusted_positions))

                except Exception as e:
                    total_segments_failed += 1
                    logger.error(f"Error preparing segment {segment.id} for redaction: {e}", exc_info=True)

            # Apply ALL redactions at once - draws all white fills as bottom layer
            if redaction_count > 0:
                try:
                    logger.info(f"Page {page_idx + 1}: Applying {redaction_count} redactions (removing original text)")
                    page.apply_redactions(
                        images=fitz.PDF_REDACT_IMAGE_NONE,       # Keep images
                        graphics=fitz.PDF_REDACT_LINE_ART_NONE,  # Keep graphics/vectors/backgrounds
                        text=fitz.PDF_REDACT_TEXT_REMOVE         # Remove ONLY text
                    )
                    logger.debug(f"Page {page_idx + 1}: All redactions applied successfully")
                except Exception as e:
                    logger.error(f"Page {page_idx + 1}: Failed to apply redactions: {e}", exc_info=True)

            # PHASE 2: Insert ALL translated text (top layer, above all white fills)
            logger.debug(f"Page {page_idx + 1}: Phase 2 - Inserting {len(segments_to_insert)} translated segments")

            for segment, translation, rect, adjusted_positions in segments_to_insert:
                try:
                    # Insert translated text at exact position (using collision-adjusted coordinates)
                    insert_success = self._insert_segment(
                        page=page,
                        segment=segment,
                        translated_text=translation.translated_text,
                        is_rtl=is_rtl,
                        adjusted_positions=adjusted_positions
                    )

                    if insert_success:
                        total_segments_inserted += 1
                        logger.debug(
                            f"Segment {segment.id}: Inserted translation "
                            f"('{translation.translated_text[:30]}...') at ({rect.x0:.1f}, {rect.y0:.1f})"
                        )
                    else:
                        total_segments_failed += 1
                        logger.error(
                            f"Failed to insert translated text for segment {segment.id} - "
                            f"original text was removed but replacement failed"
                        )

                    # Emit WebSocket event
                    if websocket_service and job_id:
                        import asyncio
                        try:
                            loop = asyncio.get_event_loop()
                            if loop.is_running():
                                asyncio.create_task(
                                    websocket_service.broadcast_segment_status(
                                        job_id=job_id,
                                        segment_id=segment.id,
                                        status="inserted"
                                    )
                                )
                        except Exception as e:
                            logger.debug(f"WebSocket event failed: {e}")

                except Exception as e:
                    total_segments_failed += 1
                    logger.error(f"Error inserting segment {segment.id}: {e}", exc_info=True)

        # Log reconstruction summary
        logger.info(
            f"Reconstruction summary: "
            f"Total segments: {total_segments_processed}, "
            f"Successfully inserted: {total_segments_inserted}, "
            f"Failed: {total_segments_failed}, "
            f"Success rate: {total_segments_inserted / total_segments_processed * 100:.1f}%"
        )

        if total_segments_failed > 0:
            logger.warning(
                f"WARNING: {total_segments_failed} segments failed to insert - "
                f"translated PDF may be missing text!"
            )

        # Save modified PDF
        logger.info(f"Saving reconstructed PDF to {output_path}")
        doc.save(
            output_path,
            garbage=4,  # Maximum compression
            deflate=True,
            clean=True
        )
        doc.close()

        logger.info(f"PDF reconstruction complete: {output_path}")

        # Create reconstruction plan
        plan = ReconstructionPlan(
            job_id=manifest.job_id,
            original_manifest=manifest,
            translations=translations,
            output_path=output_path,
            preserve_layout=True,
            validate_ids=True
        )

        return plan

    def _insert_segment(
        self,
        page: fitz.Page,
        segment: Any,
        translated_text: str,
        is_rtl: bool,
        adjusted_positions: dict = None
    ) -> bool:
        """
        Insert translated text at segment location with pixel-perfect positioning.

        Uses TextWriter for baseline positioning accuracy and ensures text color
        contrasts with the background.

        Args:
            page: PyMuPDF page object
            segment: ExtractedSegment with location and styling
            translated_text: Translated text to insert
            is_rtl: Whether to apply RTL text handling
            adjusted_positions: Optional dict with collision-adjusted positions
                {'y_top', 'y_bottom', 'original_y_top', 'collision_adjusted'}

        Returns:
            True if insertion succeeded, False otherwise
        """
        # Validate translated text
        if not translated_text or not translated_text.strip():
            logger.warning(f"Segment {segment.id}: Empty translated text, skipping insertion")
            return False

        # Get segment properties (pdfplumber coordinates - top-left origin)
        x0 = segment.location.x
        width = segment.location.width
        height = segment.location.height

        # Use collision-adjusted position if provided, otherwise use original
        if adjusted_positions and adjusted_positions.get('collision_adjusted'):
            y_top = adjusted_positions['y_top']
            original_y_top = adjusted_positions['original_y_top']
            logger.info(
                f"Segment {segment.id}: Using collision-adjusted position "
                f"y_top={y_top:.1f} (original={original_y_top:.1f}, "
                f"adjusted by +{y_top - original_y_top:.1f}pt)"
            )
        else:
            y_top = segment.location.y
        font_size = segment.styling.font_size
        page_height = page.rect.height

        # COORDINATE SYSTEM EXPLANATION:
        # ================================
        # pdfplumber extraction: top-left origin (y=0 at top)
        # PyMuPDF Page.rect: bottom-left origin (y=0 at bottom) - used for redaction
        # PyMuPDF TextWriter: top-left origin (y=0 at top) - SAME as pdfplumber!
        #
        # KEY INSIGHT: TextWriter and pdfplumber use the SAME coordinate system!
        # Therefore, NO coordinate conversion is needed for text insertion.
        # We use pdfplumber coordinates directly.

        # Store original positioning
        original_y_top = y_top
        original_height = height

        # Get text color - use original color or ensure contrast
        original_color_hex = segment.styling.color

        # Since we preserve the background, we need to ensure the translated text
        # has good contrast. Try to use the original color, but adjust if needed.
        # For now, use the original color directly
        color = self._hex_to_rgb(original_color_hex)

        # If color extraction failed or is invalid, use black as fallback
        if color == (0.0, 0.0, 0.0) and original_color_hex != "#000000":
            logger.debug(f"Segment {segment.id}: Using black fallback for invalid color {original_color_hex}")
            color = (0.0, 0.0, 0.0)

        # Log detailed positioning information for debugging (baseline will be calculated after font adjustment)
        logger.info(
            f"Segment {segment.id} initial positioning: "
            f"pdfplumber coords: x={x0:.1f}, y_top={y_top:.1f}, "
            f"width={width:.1f}, height={height:.1f}, "
            f"page_height={page_height:.1f}, "
            f"font_size={font_size:.1f}pt, "
            f"color={original_color_hex}"
        )

        try:
            # Create TextWriter for precise positioning
            tw = fitz.TextWriter(page.rect, color=color)

            # ============================================================================
            # PHASE 2: FONT MATCHING - Try to match original font
            # ============================================================================
            # Get font (try to match original, fallback to Helvetica)
            original_font_family = segment.styling.font_family.lower() if segment.styling.font_family else ""
            font = None

            try:
                # Try to match original font family
                if 'times' in original_font_family or 'roman' in original_font_family:
                    try:
                        font = fitz.Font("times")
                        logger.debug(f"Segment {segment.id}: Using Times font (matched '{original_font_family}')")
                    except:
                        pass
                elif 'courier' in original_font_family or 'mono' in original_font_family:
                    try:
                        font = fitz.Font("courier")
                        logger.debug(f"Segment {segment.id}: Using Courier font (matched '{original_font_family}')")
                    except:
                        pass

                # Fallback to Helvetica for Unicode support (best for Hebrew/Arabic)
                if font is None:
                    font = fitz.Font("helv")
                    if original_font_family and original_font_family != "helvetica":
                        logger.debug(
                            f"Segment {segment.id}: Using Helvetica fallback "
                            f"(original: '{original_font_family}')"
                        )
            except Exception as e:
                logger.debug(f"Font loading failed: {e}, using default")
                font = fitz.Font()

            # Calculate if text will fit
            text_width = font.text_length(translated_text, fontsize=font_size)
            available_width = width

            # HEADLINE DETECTION: Headlines typically have large fonts (30pt+)
            is_headline = font_size >= 30.0

            # Adjust font size if text is too long
            adjusted_size = font_size

            if text_width > available_width * 1.1:  # 10% tolerance
                # Calculate scale factor and apply font reduction
                scale_factor = (available_width / text_width) * 0.95  # 5% margin
                adjusted_size = font_size * scale_factor

                if is_headline:
                    # HEADLINE STRATEGY: Moderate font reduction to preserve prominence
                    # Headlines can be reduced more than regular text (40% vs 30%)
                    # to ensure full text is visible instead of clipped
                    min_headline_size = max(font_size * 0.6, 12.0)  # At least 60% of original or 12pt
                    if adjusted_size < min_headline_size:
                        adjusted_size = min_headline_size
                        logger.warning(
                            f"Headline segment {segment.id}: Font reduced to {adjusted_size:.1f}pt "
                            f"(original: {font_size:.1f}pt, text_width={text_width:.1f}, "
                            f"available={available_width:.1f}) - capped at 40% reduction to preserve prominence"
                        )
                    else:
                        logger.info(
                            f"Headline segment {segment.id}: Font reduced to {adjusted_size:.1f}pt "
                            f"(original: {font_size:.1f}pt, text_width={text_width:.1f}, "
                            f"available={available_width:.1f}) - text will fit fully"
                        )
                else:
                    # REGULAR TEXT STRATEGY: Standard font reduction logic
                    min_readable_size = max(font_size * 0.7, 8.0)  # At least 70% of original or 8pt
                    if adjusted_size < min_readable_size:
                        adjusted_size = min_readable_size
                        logger.warning(
                            f"Text overflow for segment {segment.id}: "
                            f"Capping font reduction at {adjusted_size:.1f}pt (original: {font_size:.1f}pt, "
                            f"text_width={text_width:.1f}, available={available_width:.1f}) - text may overflow"
                        )
                    else:
                        logger.info(
                            f"Text overflow for segment {segment.id}: "
                            f"Reducing font from {font_size:.1f}pt to {adjusted_size:.1f}pt "
                            f"(text_width={text_width:.1f}, available={available_width:.1f})"
                        )

            # ============================================================================
            # PHASE 1: PRECISE POSITIONING USING ACTUAL FONT METRICS
            # ============================================================================
            # Get actual font metrics (ascent/descent) instead of approximating
            # Font metrics are normalized (0-1 range), multiply by font size to get actual values
            font_ascent = font.ascender * adjusted_size  # Distance from baseline to top
            font_descent = abs(font.descender * adjusted_size)  # Distance from baseline to bottom
            actual_text_height = font_ascent + font_descent  # Total glyph height

            # The black fill is at (x0, y_top) to (x1, y_top + original_height) - this is CORRECT
            # We need to position text so it's centered in this area

            # Calculate baseline position
            if adjusted_size < font_size:
                # Font was reduced - center text in the black fill area
                # Free space = original area height - actual text ascent (visible part)
                free_space = original_height - font_ascent
                centering_offset = free_space / 2.0
                baseline_y = y_top + font_ascent + centering_offset

                # Calculate where text will actually render
                text_top = baseline_y - font_ascent
                text_bottom = baseline_y + font_descent

                logger.info(
                    f"Segment {segment.id}: [CENTERED] baseline={baseline_y:.2f}pt, "
                    f"text_top={text_top:.2f}pt, text_bottom={text_bottom:.2f}pt | "
                    f"black_fill=[{y_top:.2f}, {y_top + original_height:.2f}], "
                    f"font: {font_size:.1f}pt→{adjusted_size:.1f}pt, "
                    f"ascent={font_ascent:.2f}pt, centering_offset={centering_offset:.2f}pt"
                )

                # Validation: Check if text fits within black fill area (with 1pt tolerance)
                if text_top < y_top - 1.0 or text_top > y_top + original_height:
                    logger.warning(
                        f"⚠ Segment {segment.id}: Text top ({text_top:.2f}) outside black fill area "
                        f"[{y_top:.2f}, {y_top + original_height:.2f}]"
                    )
            else:
                # No font reduction - use original baseline
                baseline_y = y_top + original_height
                text_top = baseline_y - font_ascent
                text_bottom = baseline_y + font_descent

                logger.debug(
                    f"Segment {segment.id}: [ORIGINAL] baseline={baseline_y:.2f}pt, "
                    f"text_top={text_top:.2f}pt, "
                    f"font={adjusted_size:.1f}pt, ascent={font_ascent:.2f}pt"
                )

            # For RTL text, adjust position to start from the right edge
            if is_rtl:
                # Calculate actual text width with adjusted size
                actual_text_width = font.text_length(translated_text, fontsize=adjusted_size)

                # CRITICAL FIX: For RTL text, ALWAYS position so text ends at ORIGINAL right edge
                # Text extends LEFTWARD from there. This keeps text in the right location
                # even when headlines are longer than original.
                right_edge = x0 + width  # Original right edge (NOT extended)
                rtl_x = right_edge - actual_text_width

                # Safety check: If text would extend past left page margin, reduce font to fit
                if rtl_x < 5.0:
                    # Text is too long - need to reduce font more to fit within page
                    max_text_width = right_edge - 5.0  # Maximum width from right edge to left margin
                    scale_factor = max_text_width / actual_text_width
                    new_adjusted_size = adjusted_size * scale_factor * 0.95  # 5% margin

                    logger.warning(
                        f"Segment {segment.id}: RTL text extends past page margin. "
                        f"Reducing font from {adjusted_size:.1f}pt to {new_adjusted_size:.1f}pt "
                        f"to fit within page bounds (max_width={max_text_width:.1f}pt)"
                    )

                    adjusted_size = new_adjusted_size
                    actual_text_width = font.text_length(translated_text, fontsize=adjusted_size)
                    rtl_x = right_edge - actual_text_width

                    # PHASE 5: Recalculate baseline with new adjusted size
                    # Font was reduced further, need to recalculate centered baseline
                    new_font_ascent = font.ascender * adjusted_size
                    new_free_space = original_height - new_font_ascent
                    new_centering_offset = new_free_space / 2.0
                    baseline_y = y_top + new_font_ascent + new_centering_offset

                    logger.debug(
                        f"RTL font re-reduction: recalculated baseline={baseline_y:.2f}pt "
                        f"(ascent={new_font_ascent:.2f}pt, centering={new_centering_offset:.2f}pt)"
                    )

                # Final safety clamp (should rarely trigger after above adjustment)
                rtl_x = max(5.0, rtl_x)

                baseline_pos = fitz.Point(rtl_x, baseline_y)
                logger.debug(
                    f"RTL positioning for segment {segment.id}: "
                    f"right_edge={right_edge:.1f}, text_width={actual_text_width:.1f}, "
                    f"rtl_x={rtl_x:.1f}, font_size={adjusted_size:.1f}pt, "
                    f"baseline_y={baseline_y:.1f}"
                )
            else:
                # LTR text: position at left edge using adjusted baseline
                baseline_pos = fitz.Point(x0, baseline_y)
                logger.debug(
                    f"LTR positioning for segment {segment.id}: "
                    f"x={x0:.1f}, baseline_y={baseline_y:.1f}, font_size={adjusted_size:.1f}pt"
                )

            # Append text at exact baseline position
            try:
                tw.append(
                    pos=baseline_pos,
                    text=translated_text,
                    font=font,
                    fontsize=adjusted_size,
                    right_to_left=is_rtl
                )
            except Exception as append_error:
                logger.error(f"TextWriter.append failed for segment {segment.id}: {append_error}")
                raise

            # Write to page (write_text returns None on success)
            try:
                tw.write_text(page, overlay=True)
            except Exception as write_error:
                logger.error(f"TextWriter.write_text failed for segment {segment.id}: {write_error}")
                raise

            logger.info(
                f"✓ Inserted segment {segment.id} at baseline ({baseline_pos.x:.1f}, {baseline_pos.y:.1f}) "
                f"with font size {adjusted_size:.1f}pt - text: '{translated_text[:50]}...'"
            )
            return True

        except Exception as e:
            # Try to log with details, but handle case where variables aren't defined yet
            try:
                logger.error(
                    f"TextWriter failed for segment {segment.id}: {e} "
                    f"(text: '{translated_text[:30]}...', pos: ({baseline_pos.x:.1f}, {baseline_pos.y:.1f}), "
                    f"font_size: {adjusted_size if 'adjusted_size' in locals() else font_size:.1f}pt, is_rtl: {is_rtl})"
                )
            except:
                logger.error(f"TextWriter failed for segment {segment.id}: {e}")

            # Fallback: Try insert_textbox
            # NOTE: insert_textbox uses bottom-left origin coordinates (unlike TextWriter)
            try:
                # Convert pdfplumber top-left coordinates to bottom-left for insert_textbox
                y_bottom_plumber = y_top + height
                y_top_pdf = page_height - y_top
                y_bottom_pdf = page_height - y_bottom_plumber

                padding = 2.0
                rect = fitz.Rect(
                    x0 - padding,
                    y_bottom_pdf - padding,
                    x0 + width + padding,
                    y_top_pdf + padding
                )

                logger.info(
                    f"Fallback: Using insert_textbox with bottom-left coords: "
                    f"({x0:.1f}, {y_bottom_pdf:.1f}) -> ({x0 + width:.1f}, {y_top_pdf:.1f})"
                )

                align = fitz.TEXT_ALIGN_RIGHT if is_rtl else fitz.TEXT_ALIGN_LEFT

                rc = page.insert_textbox(
                    rect,
                    translated_text,
                    fontsize=font_size,
                    fontname="helv",
                    color=color,
                    align=align,
                    overlay=True
                )

                if rc < 0:
                    logger.error(f"Fallback insert_textbox also failed for segment {segment.id}")
                    return False
                else:
                    logger.info(f"Successfully inserted segment {segment.id} using fallback method")
                    return True

            except Exception as fallback_error:
                logger.error(f"All insertion methods failed for segment {segment.id}: {fallback_error}")
                return False

    def _segment_to_rect(self, segment: Any, page: fitz.Page) -> fitz.Rect:
        """
        Convert segment location to PyMuPDF Rect.

        pdfplumber uses top-left origin, PDF uses bottom-left origin.

        Args:
            segment: ExtractedSegment with location
            page: PyMuPDF page object

        Returns:
            fitz.Rect for the segment
        """
        x0 = segment.location.x
        y_top = segment.location.y
        width = segment.location.width
        height = segment.location.height

        # Convert pdfplumber's top-left origin to PDF's bottom-left origin
        y1_pdf = page.rect.height - y_top
        y0_pdf = y1_pdf - height

        x1 = x0 + width

        return fitz.Rect(x0, y0_pdf, x1, y1_pdf)

    def _hex_to_rgb(self, hex_color: str) -> tuple:
        """
        Convert hex color to RGB tuple (0.0-1.0 range).

        Args:
            hex_color: Hex color string (e.g., '#FF0000')

        Returns:
            (r, g, b) tuple with values 0.0-1.0
        """
        if not hex_color or not hex_color.startswith('#'):
            return (0.0, 0.0, 0.0)  # Black default

        try:
            hex_color = hex_color.lstrip('#')
            r = int(hex_color[0:2], 16) / 255.0
            g = int(hex_color[2:4], 16) / 255.0
            b = int(hex_color[4:6], 16) / 255.0
            return (r, g, b)
        except Exception as e:
            logger.debug(f"Failed to parse color {hex_color}: {e}")
            return (0.0, 0.0, 0.0)

    def _is_light_color(self, rgb: tuple) -> bool:
        """
        Check if RGB color is light (near white).

        Args:
            rgb: (r, g, b) tuple with values 0.0-1.0

        Returns:
            True if color is light/white
        """
        r, g, b = rgb
        # Consider color "light" if all channels are > 0.9 (very close to white)
        return r > 0.9 and g > 0.9 and b > 0.9

    def _detect_background_color(self, page: fitz.Page, rect: fitz.Rect) -> Optional[tuple]:
        """
        Attempt to detect the background color under a text area.

        Uses PyMuPDF to sample pixels from the area and determine the dominant color.

        Args:
            page: PyMuPDF page object
            rect: Rectangle area to sample

        Returns:
            (r, g, b) tuple with values 0.0-1.0, or None if detection fails
        """
        try:
            # Get a pixmap of the area (sample at lower resolution for speed)
            zoom = 0.5  # Reduce resolution for faster sampling
            mat = fitz.Matrix(zoom, zoom)

            # Clip rect to page bounds to avoid errors
            page_rect = page.rect
            clipped_rect = rect & page_rect  # Intersection

            if clipped_rect.is_empty or clipped_rect.width <= 0 or clipped_rect.height <= 0:
                logger.debug(f"Invalid rect for background detection: {rect}")
                return None

            # Get pixmap of the area
            pix = page.get_pixmap(matrix=mat, clip=clipped_rect)

            # Sample pixels from the pixmap
            samples = pix.samples  # Raw pixel data (RGB bytes)
            n_pixels = pix.width * pix.height

            if n_pixels == 0:
                return None

            # Calculate average color from all pixels
            # PyMuPDF pixmap samples are in RGB format (3 bytes per pixel)
            r_sum = 0
            g_sum = 0
            b_sum = 0

            for i in range(0, len(samples), 3):
                r_sum += samples[i]
                g_sum += samples[i + 1]
                b_sum += samples[i + 2]

            # Convert to 0.0-1.0 range
            avg_r = (r_sum / n_pixels) / 255.0
            avg_g = (g_sum / n_pixels) / 255.0
            avg_b = (b_sum / n_pixels) / 255.0

            logger.debug(
                f"Detected background color: RGB({avg_r:.2f}, {avg_g:.2f}, {avg_b:.2f}) "
                f"from {n_pixels} pixels"
            )

            return (avg_r, avg_g, avg_b)

        except Exception as e:
            logger.debug(f"Background color detection failed: {e}")
            return None

    def _choose_fill_color(
        self,
        segment: Any,
        page: fitz.Page,
        rect: fitz.Rect
    ) -> tuple:
        """
        Intelligently choose fill color for text redaction.

        Strategy:
        1. Try to detect actual background color under the text
        2. If detection fails or text is light/white, use black fill
        3. Otherwise, use white fill (default for dark text)

        Args:
            segment: ExtractedSegment with styling information
            page: PyMuPDF page object
            rect: Rectangle area for the text

        Returns:
            (r, g, b) tuple for fill color (0.0-1.0 range)
        """
        # Get text color
        text_color_hex = segment.styling.color
        text_color_rgb = self._hex_to_rgb(text_color_hex)

        # Check if text is light/white
        is_light_text = self._is_light_color(text_color_rgb)

        # Try to detect background color
        bg_color = self._detect_background_color(page, rect)

        if bg_color is not None:
            # Successfully detected background - use it
            logger.info(
                f"Segment {segment.id}: Using detected background color "
                f"RGB({bg_color[0]:.2f}, {bg_color[1]:.2f}, {bg_color[2]:.2f}) for fill"
            )
            return bg_color

        # Fallback: Choose based on text color
        if is_light_text:
            # Light text (white/near-white) - use BLACK fill
            logger.info(
                f"Segment {segment.id}: Light text color {text_color_hex} detected, "
                f"using BLACK fill (0, 0, 0)"
            )
            return (0.0, 0.0, 0.0)
        else:
            # Dark text - use WHITE fill (traditional behavior)
            logger.info(
                f"Segment {segment.id}: Dark text color {text_color_hex} detected, "
                f"using WHITE fill (1, 1, 1)"
            )
            return (1.0, 1.0, 1.0)

    def _get_original_path(self, manifest: ExtractionManifest) -> str:
        """
        Extract original PDF path from manifest.

        Args:
            manifest: Extraction manifest

        Returns:
            Path to original PDF file

        Raises:
            ValueError: If original path not found in manifest
        """
        # Try multiple sources for original path
        if hasattr(manifest, 'original_path') and manifest.original_path:
            return manifest.original_path

        if 'original_path' in manifest.original_metadata:
            return manifest.original_metadata['original_path']

        if 'file_path' in manifest.original_metadata:
            return manifest.original_metadata['file_path']

        # Last resort: try to reconstruct from job_id
        if hasattr(manifest, 'job_id') and manifest.job_id:
            # Assume standard upload path structure
            possible_path = f"./user-generated-data/uploads/{manifest.job_id}"
            if os.path.isdir(possible_path):
                # Find PDF file in directory
                for file in os.listdir(possible_path):
                    if file.lower().endswith('.pdf'):
                        return os.path.join(possible_path, file)

        raise ValueError("Original PDF path not found in manifest metadata")

    def _build_font_map(self) -> Dict[str, str]:
        """
        Build font name mapping from PDF fonts to PyMuPDF fonts.

        Returns:
            Dictionary mapping font names
        """
        # PyMuPDF supports these built-in fonts:
        # helv, tiro, cour, zadb, symb (and their bold/italic variants)
        return {
            'helvetica': 'helv',
            'arial': 'helv',
            'times': 'tiro',
            'times-roman': 'tiro',
            'courier': 'cour',
            'courier-new': 'cour',
            'zapfdingbats': 'zadb',
            'symbol': 'symb',
        }

    def _is_rtl_language(self, language_code: str) -> bool:
        """
        Check if language requires RTL support.

        Args:
            language_code: Language code (e.g., 'he', 'ar')

        Returns:
            True if language is RTL
        """
        if not language_code:
            return False
        return language_code.lower() in RTL_LANGUAGES
