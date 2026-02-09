"""
Segment extraction engine for the ID-based translation pipeline.

This module implements character-level text extraction with clustering
to identify text segments, assign stable IDs, and capture complete styling.

Key principles:
- Every text segment gets a unique, stable ID
- Complete styling metadata (font, size, color, position) captured
- Deterministic: same input = same segments with same IDs
- No text lost or merged inappropriately
"""

import os
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
import pdfplumber
from PyPDF2 import PdfReader
import fitz  # PyMuPDF
import logging

from app.models.segment import (
    ExtractedSegment,
    SegmentLocation,
    SegmentStyling,
    SegmentType,
    ExtractionManifest,
    generate_segment_id
)

logger = logging.getLogger(__name__)


class PDFSegmentExtractor:
    """
    Extract text segments from PDF files with ID-based tracking.

    Uses character-level data from pdfplumber to identify text blocks,
    then assigns stable IDs and captures complete styling information.
    """

    def __init__(
        self,
        job_id: str,
        proximity_threshold: float = 10.0,  # Characters within 10pts are grouped
        line_threshold: float = 3.0,        # Vertical distance for same line
        min_segment_length: int = 1,        # Minimum characters per segment
        word_spacing_threshold: float = 2.0 # Gap to insert space between words
    ):
        """
        Initialize PDF segment extractor.

        Args:
            job_id: Job identifier (used for segment ID generation)
            proximity_threshold: Maximum horizontal distance between characters to group them
            line_threshold: Maximum vertical distance to consider characters on same line
            min_segment_length: Minimum number of characters for a valid segment
            word_spacing_threshold: Gap between characters to insert a space (for word boundaries)
        """
        self.job_id = job_id
        self.proximity_threshold = proximity_threshold
        self.line_threshold = line_threshold
        self.min_segment_length = min_segment_length
        self.word_spacing_threshold = word_spacing_threshold

    def extract(self, file_path: str) -> ExtractionManifest:
        """
        Extract all text segments from a PDF file.

        Args:
            file_path: Path to PDF file

        Returns:
            ExtractionManifest containing all extracted segments

        Raises:
            FileNotFoundError: If file doesn't exist
            ValueError: If file is invalid
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        logger.info(f"Starting segment extraction for job {self.job_id}: {file_path}")

        try:
            # Extract metadata
            metadata = self._extract_metadata(file_path)

            # Extract segments from all pages
            segments = []
            total_chars = 0
            segment_counter = 0

            with pdfplumber.open(file_path) as pdf:
                for page_idx, page in enumerate(pdf.pages):
                    logger.info(f"Processing page {page_idx + 1}/{len(pdf.pages)}")

                    page_segments = self._extract_page_segments(
                        page=page,
                        page_index=page_idx,
                        segment_start_index=segment_counter
                    )

                    segments.extend(page_segments)
                    total_chars += sum(len(seg.text) for seg in page_segments)
                    segment_counter += len(page_segments)

            # Create manifest
            manifest = ExtractionManifest(
                job_id=self.job_id,
                segments=segments,
                total_segments=len(segments),
                total_chars=total_chars,
                file_type="pdf",
                original_metadata=metadata,
                extraction_timestamp=datetime.utcnow().isoformat() + "Z"
            )

            # Validate manifest
            is_valid, errors = manifest.validate()
            if not is_valid:
                logger.warning(f"Extraction validation warnings: {errors}")
            else:
                logger.info("Extraction validation passed successfully")

            # Log detailed extraction statistics
            avg_segment_length = total_chars / len(segments) if len(segments) > 0 else 0
            logger.info(
                f"Extraction complete: {len(segments)} segments, "
                f"{total_chars} characters from {self.job_id} "
                f"(avg segment length: {avg_segment_length:.1f} chars)"
            )

            # Warn if extraction seems too sparse
            if len(segments) > 0 and avg_segment_length < 5:
                logger.warning(
                    f"Extraction may have fragmented text - average segment length is very low ({avg_segment_length:.1f} chars)"
                )

            return manifest

        except Exception as e:
            logger.error(f"Extraction failed for {self.job_id}: {e}", exc_info=True)
            raise ValueError(f"Failed to extract segments from PDF: {str(e)}")

    def _extract_metadata(self, file_path: str) -> Dict[str, Any]:
        """Extract PDF metadata using PyPDF2."""
        metadata = {
            'original_path': file_path,  # Store original file path for reconstruction
            'file_path': file_path  # Alternate key for compatibility
        }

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

            # Clean up metadata
            for key in list(metadata.keys()):
                if metadata[key] is None:
                    metadata[key] = ''
                elif isinstance(metadata[key], str):
                    metadata[key] = metadata[key].strip()

        except Exception as e:
            logger.warning(f"Metadata extraction failed: {e}")

        return metadata

    def _extract_page_segments(
        self,
        page,
        page_index: int,
        segment_start_index: int
    ) -> List[ExtractedSegment]:
        """
        Extract text segments from a single page using character clustering.

        Uses multi-strategy approach for maximum completeness:
        1. Primary: pdfplumber character-level data (best for positioning)
        2. Fallback: PyMuPDF if pdfplumber finds insufficient text

        Args:
            page: pdfplumber page object
            page_index: 0-based page number
            segment_start_index: Starting index for segment numbering

        Returns:
            List of extracted segments from this page
        """
        # Strategy 1: Get character-level data from pdfplumber
        chars = page.chars

        # Strategy 2: If pdfplumber found no/few characters, try PyMuPDF
        if not chars or len(chars) < 10:  # Threshold: less than 10 chars suggests incomplete extraction
            logger.warning(f"Page {page_index}: pdfplumber found only {len(chars) if chars else 0} chars, trying PyMuPDF")

            try:
                # Get file path from pdfplumber page
                pdf_path = page.pdf.stream.name if hasattr(page.pdf, 'stream') else None

                if pdf_path:
                    pymupdf_chars = self._extract_chars_with_pymupdf(pdf_path, page_index)

                    if pymupdf_chars and len(pymupdf_chars) > len(chars) if chars else 0:
                        logger.info(f"Page {page_index}: PyMuPDF found {len(pymupdf_chars)} chars vs pdfplumber {len(chars) if chars else 0}")
                        chars = pymupdf_chars
            except Exception as e:
                logger.warning(f"Page {page_index}: PyMuPDF fallback failed: {e}")

        if not chars:
            logger.warning(f"Page {page_index}: No characters found (both extraction strategies failed)")
            return []

        logger.info(f"Page {page_index}: Processing {len(chars)} characters")

        # Cluster characters into text blocks
        text_blocks = self._cluster_characters_into_blocks(chars)

        # Convert blocks to segments
        segments = []
        total_chars_in_segments = 0
        skipped_segments = 0

        for block_idx, block in enumerate(text_blocks):
            segment_id = generate_segment_id(self.job_id, page_index, segment_start_index + block_idx)

            segment = self._create_segment_from_block(
                block=block,
                segment_id=segment_id,
                page_index=page_index,
                order=segment_start_index + block_idx
            )

            if segment and len(segment.text) >= self.min_segment_length:
                segments.append(segment)
                total_chars_in_segments += len(segment.text)
            else:
                skipped_segments += 1
                if segment:
                    logger.debug(f"Skipped segment {segment_id}: text too short ('{segment.text[:20]}...')")

        # Validate extraction completeness
        total_input_chars = len(chars)
        extraction_ratio = total_chars_in_segments / total_input_chars if total_input_chars > 0 else 0

        logger.info(
            f"Page {page_index}: Extracted {len(segments)} segments "
            f"({total_chars_in_segments} chars from {total_input_chars} input chars, "
            f"ratio: {extraction_ratio:.2%}, skipped: {skipped_segments} blocks)"
        )

        # Warn if significant character loss
        if extraction_ratio < 0.9 and total_input_chars > 10:
            logger.warning(
                f"Page {page_index}: Potential text loss detected - only {extraction_ratio:.1%} "
                f"of characters captured in segments ({total_chars_in_segments}/{total_input_chars})"
            )

        return segments

    def _cluster_characters_into_blocks(self, chars: List[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
        """
        Group characters into text blocks using proximity clustering.

        Characters that are close together (same line, similar y-coordinate)
        are grouped into the same block.

        Args:
            chars: List of character dictionaries from pdfplumber

        Returns:
            List of character blocks (each block is a list of characters)
        """
        if not chars:
            return []

        # Sort characters by position (top to bottom, left to right)
        sorted_chars = sorted(chars, key=lambda c: (c['top'], c['x0']))

        blocks = []
        current_block = [sorted_chars[0]]

        for char in sorted_chars[1:]:
            last_char = current_block[-1]

            # Check if character belongs to current block
            # Characters are in same block if:
            # 1. Similar vertical position (same line) - use tighter threshold
            # 2. Close horizontal position (not too far from previous char)
            vertical_distance = abs(char['top'] - last_char['top'])
            horizontal_distance = char['x0'] - last_char['x1']

            # Use tighter vertical threshold for same-line detection
            on_same_line = vertical_distance <= self.line_threshold

            # Allow reasonable gaps for word spacing, but not too large
            # Also allow negative distance (overlapping characters common in PDFs)
            close_horizontally = -5.0 <= horizontal_distance <= self.proximity_threshold

            if on_same_line and close_horizontally:
                current_block.append(char)
            else:
                # Start new block
                if current_block:
                    blocks.append(current_block)
                current_block = [char]

        # Add final block
        if current_block:
            blocks.append(current_block)

        logger.debug(f"Clustered {len(chars)} characters into {len(blocks)} blocks")
        return blocks

    def _create_segment_from_block(
        self,
        block: List[Dict[str, Any]],
        segment_id: str,
        page_index: int,
        order: int
    ) -> Optional[ExtractedSegment]:
        """
        Create an ExtractedSegment from a character block.

        Args:
            block: List of characters forming this text block
            segment_id: Unique segment identifier
            page_index: 0-based page number
            order: Insertion order

        Returns:
            ExtractedSegment or None if block is invalid
        """
        if not block:
            return None

        # Extract text with proper word spacing
        text_parts = []
        for i, char in enumerate(block):
            char_text = char.get('text', '')

            if i > 0:
                # Calculate horizontal gap from previous character
                prev_char = block[i - 1]
                gap = char['x0'] - prev_char['x1']

                # Add space if gap is significant (indicates word boundary)
                if gap > self.word_spacing_threshold:
                    text_parts.append(' ')

            text_parts.append(char_text)

        text = ''.join(text_parts)

        if not text.strip():
            return None

        # Calculate bounding box
        x0 = min(char['x0'] for char in block)
        y0 = min(char['top'] for char in block)
        x1 = max(char['x1'] for char in block)
        y1 = max(char['bottom'] for char in block)

        location = SegmentLocation(
            page_index=page_index,
            x=x0,
            y=y0,
            width=x1 - x0,
            height=y1 - y0,
            container_type="text_box",
            z_index=order  # Use order as z-index
        )

        # Extract styling from most common font in block
        styling = self._extract_styling_from_block(block)

        # Determine segment type (basic heuristic)
        segment_type = self._determine_segment_type(text, styling)

        return ExtractedSegment(
            id=segment_id,
            text=text,
            location=location,
            styling=styling,
            type=segment_type,
            order=order,
            parent_id=None,
            metadata={}
        )

    def _extract_styling_from_block(self, block: List[Dict[str, Any]]) -> SegmentStyling:
        """
        Extract styling information from a character block.

        Uses the most common font properties in the block.

        Args:
            block: List of characters

        Returns:
            SegmentStyling with font properties
        """
        if not block:
            return SegmentStyling()

        # Collect font properties
        fonts = [char.get('fontname', 'Helvetica') for char in block]
        sizes = [char.get('size', 12.0) for char in block]

        # Get most common font
        font_family = max(set(fonts), key=fonts.count) if fonts else "Helvetica"
        font_size = max(set(sizes), key=sizes.count) if sizes else 12.0

        # Detect bold/italic from font name
        font_weight = "bold" if "bold" in font_family.lower() else "normal"
        font_style = "italic" if "italic" in font_family.lower() else "normal"

        # Extract color from characters
        color = self._extract_color_from_block(block)

        # Detect alignment based on position within line
        # Note: This is a simplified heuristic - proper alignment detection would require page width
        alignment = "left"  # Default

        return SegmentStyling(
            font_family=font_family,
            font_size=float(font_size),
            font_weight=font_weight,
            font_style=font_style,
            color=color,
            alignment=alignment,
            rtl=False,  # Will be set later based on target language
            line_height=None,
            letter_spacing=None
        )

    def _extract_color_from_block(self, block: List[Dict[str, Any]]) -> str:
        """
        Extract the most common text color from a character block.

        Args:
            block: List of character dictionaries from pdfplumber

        Returns:
            Hex color string (e.g., '#FF0000')
        """
        if not block:
            return "#000000"

        # Collect colors from characters
        colors = []
        for char in block:
            # pdfplumber provides 'non_stroking_color' for fill color (text color)
            color = char.get('non_stroking_color')
            if color is not None:
                colors.append(color)

        if not colors:
            return "#000000"  # Default to black

        # Get most common color
        most_common_color = max(set(map(tuple, colors)), key=lambda c: sum(1 for x in colors if tuple(x) == c))

        # Convert to hex
        try:
            # Color can be RGB tuple (0-1 range) or list
            if isinstance(most_common_color, (list, tuple)) and len(most_common_color) >= 3:
                r, g, b = most_common_color[:3]

                # Check if values are 0-1 range (PDF standard) or 0-255 range
                if all(0 <= c <= 1 for c in [r, g, b]):
                    # Convert 0-1 range to 0-255
                    r_int = int(r * 255)
                    g_int = int(g * 255)
                    b_int = int(b * 255)
                else:
                    # Already 0-255 range
                    r_int = int(r)
                    g_int = int(g)
                    b_int = int(b)

                return f"#{r_int:02x}{g_int:02x}{b_int:02x}"
        except Exception as e:
            logger.debug(f"Failed to convert color {most_common_color}: {e}")

        return "#000000"  # Fallback to black

    def _determine_segment_type(self, text: str, styling: SegmentStyling) -> SegmentType:
        """
        Determine the type of segment based on text and styling.

        This is a basic heuristic and could be improved with more
        sophisticated analysis.

        Args:
            text: Segment text
            styling: Segment styling

        Returns:
            SegmentType enum value
        """
        # Check if it's likely a heading (large font, bold)
        if styling.font_size >= 18 or styling.font_weight == "bold":
            if len(text) < 100:  # Short text
                return SegmentType.HEADING

        # Check if it's a list item (starts with bullet or number)
        text_stripped = text.strip()
        if text_stripped and text_stripped[0] in ['•', '●', '○', '-', '–']:
            return SegmentType.LIST_ITEM
        if text_stripped and text_stripped[0].isdigit() and '.' in text_stripped[:5]:
            return SegmentType.LIST_ITEM

        # Default to paragraph
        return SegmentType.PARAGRAPH

    def _extract_chars_with_pymupdf(self, file_path: str, page_index: int) -> List[Dict[str, Any]]:
        """
        Extract character-level data using PyMuPDF as fallback.

        Converts PyMuPDF's character format to pdfplumber-compatible format
        for consistent downstream processing.

        Args:
            file_path: Path to PDF file
            page_index: Page index

        Returns:
            List of character dictionaries compatible with pdfplumber format
        """
        chars = []

        try:
            with fitz.open(file_path) as doc:
                page = doc[page_index]

                # Extract text with detailed character information
                # Using "dict" mode gives us detailed positioning data
                text_dict = page.get_text("dict")

                for block in text_dict.get("blocks", []):
                    if block.get("type") != 0:  # Skip non-text blocks
                        continue

                    for line in block.get("lines", []):
                        for span in line.get("spans", []):
                            # Extract characters from this span
                            span_text = span.get("text", "")
                            font_name = span.get("font", "Unknown")
                            font_size = span.get("size", 12)
                            color = span.get("color", 0)  # Integer color value
                            bbox = span.get("bbox", [0, 0, 0, 0])

                            # Estimate character positions within the span
                            # PyMuPDF gives span-level positions, we need char-level
                            if span_text:
                                x0, y0, x1, y1 = bbox
                                char_width = (x1 - x0) / len(span_text) if len(span_text) > 0 else 0

                                for idx, char in enumerate(span_text):
                                    char_x0 = x0 + (idx * char_width)
                                    char_x1 = char_x0 + char_width

                                    # Convert to pdfplumber-compatible format
                                    char_dict = {
                                        "text": char,
                                        "x0": char_x0,
                                        "x1": char_x1,
                                        "top": y0,
                                        "bottom": y1,
                                        "fontname": font_name,
                                        "size": font_size,
                                        "stroking_color": self._convert_pymupdf_color(color),
                                        "non_stroking_color": self._convert_pymupdf_color(color),
                                        # pdfplumber expects these keys
                                        "width": char_width,
                                        "height": y1 - y0,
                                    }
                                    chars.append(char_dict)

            logger.info(f"PyMuPDF extracted {len(chars)} characters from page {page_index}")

        except Exception as e:
            logger.error(f"PyMuPDF character extraction failed for page {page_index}: {e}", exc_info=True)

        return chars

    def _convert_pymupdf_color(self, color_int: int) -> tuple:
        """
        Convert PyMuPDF integer color to RGB tuple.

        Args:
            color_int: Color as integer (RGB packed)

        Returns:
            RGB tuple (values 0-1)
        """
        try:
            # PyMuPDF color is packed as RGB integer
            r = ((color_int >> 16) & 0xFF) / 255.0
            g = ((color_int >> 8) & 0xFF) / 255.0
            b = (color_int & 0xFF) / 255.0
            return (r, g, b)
        except Exception:
            return (0, 0, 0)  # Black as fallback


def extract_segments_from_pdf(file_path: str, job_id: str) -> ExtractionManifest:
    """
    Convenience function to extract segments from a PDF file.

    Args:
        file_path: Path to PDF file
        job_id: Job identifier

    Returns:
        ExtractionManifest with all extracted segments
    """
    extractor = PDFSegmentExtractor(job_id=job_id)
    return extractor.extract(file_path)
