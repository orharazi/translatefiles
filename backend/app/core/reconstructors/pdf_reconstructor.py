"""
PDF document reconstructor.

This module provides functionality to reconstruct PDF files with
translated text. Note: Complex PDFs may lose some formatting.
"""

import os
import logging
from typing import Any, Dict, List, Optional

from reportlab.lib.pagesizes import letter, A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak
)
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

# RTL support imports
try:
    from arabic_reshaper import reshape
    from bidi.algorithm import get_display
    RTL_SUPPORT_AVAILABLE = True
except ImportError:
    RTL_SUPPORT_AVAILABLE = False

from .base_reconstructor import BaseReconstructor

logger = logging.getLogger(__name__)

# Language codes that require RTL (Right-to-Left) support
RTL_LANGUAGES = {
    'he', 'hebrew',      # Hebrew
    'ar', 'arabic',      # Arabic
    'fa', 'persian', 'farsi',  # Persian/Farsi
    'ur', 'urdu',        # Urdu
    'yi', 'yiddish',     # Yiddish
    'iw'                 # Hebrew (old ISO 639 code)
}


def is_rtl_language(language_code: str) -> bool:
    """
    Check if a language requires RTL (Right-to-Left) text support.

    Args:
        language_code: Language code (e.g., 'he', 'ar', 'Hebrew')

    Returns:
        True if language requires RTL support
    """
    if not language_code:
        return False
    return language_code.lower() in RTL_LANGUAGES


def process_rtl_text(text: str) -> str:
    """
    Process text for RTL languages to ensure proper character ordering.

    Args:
        text: Original text in RTL language

    Returns:
        Processed text ready for PDF rendering
    """
    if not RTL_SUPPORT_AVAILABLE:
        return text

    try:
        # Reshape Arabic characters (also handles Hebrew mixed with Arabic)
        reshaped_text = reshape(text)
        # Apply bidirectional algorithm
        bidi_text = get_display(reshaped_text)
        return bidi_text
    except Exception:
        # Fallback to original text if processing fails
        return text


class PDFReconstructor(BaseReconstructor):
    """
    Reconstructor for PDF files.

    Creates new PDFs with translated text while attempting to maintain
    the original layout. Note: Complex PDFs with intricate layouts may
    not be perfectly preserved.
    """

    def __init__(self):
        """Initialize the PDF reconstructor with Unicode font support."""
        super().__init__()
        self.supported_extensions = ['.pdf']
        self._fonts_registered = False
        self._font_name = 'Helvetica'  # Default
        self._register_unicode_fonts()

    def _register_unicode_fonts(self):
        """Register Unicode fonts for Hebrew, Arabic, etc."""
        if self._fonts_registered:
            return

        # Try multiple font paths (Linux, macOS, Windows)
        font_paths = [
            # macOS
            ('/System/Library/Fonts/ArialHB.ttc', 'ArialHebrew'),
            ('/System/Library/Fonts/Supplemental/Arial.ttf', 'Arial'),
            # Linux
            ('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 'DejaVuSans'),
            # Windows
            ('C:/Windows/Fonts/arial.ttf', 'Arial'),
        ]

        for font_path, font_name in font_paths:
            try:
                if os.path.exists(font_path):
                    pdfmetrics.registerFont(TTFont(font_name, font_path))
                    self._fonts_registered = True
                    self._font_name = font_name
                    logger.info(f"Unicode font registered: {font_name} from {font_path}")
                    return
            except Exception as e:
                logger.debug(f"Failed to register {font_name} from {font_path}: {e}")
                continue

        # Fallback: use default font
        logger.warning("No Unicode fonts found. Hebrew/Arabic text may show as black boxes.")
        self._font_name = 'Helvetica'  # Default fallback

    def reconstruct(
        self,
        translated_text: List[str],
        structure_info: Dict[str, Any],
        output_path: str,
        metadata: Dict[str, Any] = None,
        target_language: str = None
    ) -> str:
        """
        Reconstruct a PDF file with translated text.

        Args:
            translated_text: List of translated text for each page
            structure_info: Structural information from the parser
            output_path: Path where the reconstructed file should be saved
            metadata: Optional metadata to include
            target_language: Target language code for RTL detection

        Returns:
            Path to the reconstructed document

        Raises:
            ValueError: If the structure info is invalid
            Exception: For other reconstruction errors
        """
        if not self.validate_structure(structure_info):
            raise ValueError("Invalid structure information")

        try:
            output_path = self.prepare_output_path(output_path)

            # Determine if RTL support is needed
            is_rtl = is_rtl_language(target_language) if target_language else False
            logger.info(f"PDF reconstruction for language '{target_language}', RTL: {is_rtl}")

            # Process RTL text if needed
            if is_rtl and RTL_SUPPORT_AVAILABLE:
                logger.info("Processing RTL text with bidirectional algorithm")
                translated_text = [process_rtl_text(text) for text in translated_text]
            elif is_rtl and not RTL_SUPPORT_AVAILABLE:
                logger.warning("RTL language detected but RTL libraries not available. Text may not render correctly.")

            # Determine page size from first page
            page_size = self._get_page_size(structure_info)

            # Create PDF document
            doc = SimpleDocTemplate(
                output_path,
                pagesize=page_size,
                rightMargin=72,
                leftMargin=72,
                topMargin=72,
                bottomMargin=18
            )

            # Build document content
            story = []
            styles = getSampleStyleSheet()

            # Add custom styles with RTL support
            self._add_custom_styles(styles, structure_info, is_rtl=is_rtl)

            # Process each page
            for page_idx, page_text in enumerate(translated_text):
                page_info = structure_info['pages'][page_idx] if page_idx < len(
                    structure_info['pages']
                ) else {}

                # Add page content
                page_elements = self._create_page_content(
                    page_text,
                    page_info,
                    styles
                )
                story.extend(page_elements)

                # Add page break if not last page
                if page_idx < len(translated_text) - 1:
                    story.append(PageBreak())

            # Set metadata if provided
            if metadata:
                doc.title = metadata.get('title', '')
                doc.author = metadata.get('author', '')
                doc.subject = metadata.get('subject', '')

            # Build PDF
            doc.build(story)

            return output_path

        except Exception as e:
            raise Exception(f"Error reconstructing PDF: {str(e)}")

    def _get_page_size(self, structure_info: Dict[str, Any]) -> tuple:
        """
        Determine page size from structure information.

        Args:
            structure_info: Structural information

        Returns:
            Page size tuple (width, height)
        """
        try:
            if structure_info.get('pages'):
                first_page = structure_info['pages'][0]
                width = first_page.get('width', 612)  # Default to letter width
                height = first_page.get('height', 792)  # Default to letter height
                return (width, height)
        except Exception:
            pass

        return letter  # Default to letter size

    def _add_custom_styles(
        self,
        styles,
        structure_info: Dict[str, Any],
        is_rtl: bool = False
    ):
        """
        Add custom paragraph styles based on structure information.

        Args:
            styles: StyleSheet object
            structure_info: Structural information
            is_rtl: Whether to use RTL alignment
        """
        try:
            # Extract font information from structure
            fonts = []
            for page_info in structure_info.get('pages', []):
                page_fonts = page_info.get('chars', [])
                fonts.extend(page_fonts)

            # Determine font settings
            font_name = self._font_name if self._fonts_registered else 'Helvetica'
            font_size = 12
            alignment = TA_RIGHT if is_rtl else TA_LEFT

            # Get most common font size if available
            if fonts:
                font_counts = {}
                for font in fonts:
                    font_key = f"{font['name']}_{font['size']}"
                    font_counts[font_key] = font_counts.get(font_key, 0) + 1

                if font_counts:
                    most_common = max(font_counts.items(), key=lambda x: x[1])[0]
                    _, size_str = most_common.rsplit('_', 1)
                    font_size = float(size_str)

            # Create custom style with Unicode font support
            custom_style = ParagraphStyle(
                'CustomBody',
                parent=styles['Normal'],
                fontName=font_name,
                fontSize=font_size,
                leading=font_size * 1.2,
                alignment=alignment
            )
            styles.add(custom_style)

            logger.debug(
                f"Custom style created: font={font_name}, size={font_size}, rtl={is_rtl}"
            )

        except Exception as e:
            logger.warning(f"Custom style creation failed: {e}")

    def _create_page_content(
        self,
        page_text: str,
        page_info: Dict[str, Any],
        styles
    ) -> List:
        """
        Create content elements for a page.

        Args:
            page_text: Translated text for the page
            page_info: Structural information for the page
            styles: StyleSheet object

        Returns:
            List of ReportLab flowable elements
        """
        elements = []

        try:
            # Check for tables
            if '[TABLE]' in page_text:
                elements.extend(
                    self._process_text_with_tables(page_text, page_info, styles)
                )
            else:
                # Process as regular paragraphs
                paragraphs = page_text.split('\n\n')
                for para_text in paragraphs:
                    if para_text.strip():
                        para = self._create_paragraph(para_text.strip(), styles)
                        elements.append(para)
                        elements.append(Spacer(1, 0.2 * inch))

        except Exception:
            # Fallback: add as simple text
            if page_text.strip():
                para = Paragraph(page_text, styles['Normal'])
                elements.append(para)

        return elements

    def _process_text_with_tables(
        self,
        page_text: str,
        page_info: Dict[str, Any],
        styles
    ) -> List:
        """
        Process text that contains tables.

        Args:
            page_text: Page text with table markers
            page_info: Page information
            styles: StyleSheet object

        Returns:
            List of elements including tables
        """
        elements = []
        parts = page_text.split('[TABLE]')

        for part in parts:
            if '[/TABLE]' in part:
                # Split into table and remaining text
                table_text, remaining = part.split('[/TABLE]', 1)

                # Create table
                table = self._create_table(table_text.strip(), page_info)
                if table:
                    elements.append(table)
                    elements.append(Spacer(1, 0.3 * inch))

                # Add remaining text
                if remaining.strip():
                    para = self._create_paragraph(remaining.strip(), styles)
                    elements.append(para)
                    elements.append(Spacer(1, 0.2 * inch))
            else:
                # Regular text
                if part.strip():
                    para = self._create_paragraph(part.strip(), styles)
                    elements.append(para)
                    elements.append(Spacer(1, 0.2 * inch))

        return elements

    def _create_paragraph(self, text: str, styles) -> Paragraph:
        """
        Create a paragraph with appropriate styling.

        Args:
            text: Paragraph text
            styles: StyleSheet object

        Returns:
            Paragraph object
        """
        # Use custom style if available, otherwise use Normal
        style = styles.get('CustomBody', styles['Normal'])

        # Handle special formatting (basic HTML tags are supported)
        text = text.replace('\n', '<br/>')

        return Paragraph(text, style)

    def _create_table(
        self,
        table_text: str,
        page_info: Dict[str, Any]
    ) -> Optional[Table]:
        """
        Create a table from text.

        Args:
            table_text: Table text with rows separated by newlines
            page_info: Page information

        Returns:
            Table object or None if creation fails
        """
        try:
            # Parse table data
            rows = []
            for line in table_text.strip().split('\n'):
                if line.strip():
                    cells = [cell.strip() for cell in line.split('|')]
                    rows.append(cells)

            if not rows:
                return None

            # Create table
            table = Table(rows)

            # Apply table style
            table_style = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, 0), 10),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
                ('FONTNAME', (0, 1), (-1, -1), 'Helvetica'),
                ('FONTSIZE', (0, 1), (-1, -1), 9),
                ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ])

            table.setStyle(table_style)

            return table

        except Exception:
            return None

    def _extract_tables_from_structure(
        self,
        page_info: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Extract table information from page structure.

        Args:
            page_info: Page information dictionary

        Returns:
            List of table information dictionaries
        """
        return page_info.get('tables', [])

    def create_simple_pdf(
        self,
        translated_text: List[str],
        output_path: str,
        metadata: Dict[str, Any] = None
    ) -> str:
        """
        Create a simple PDF without structure preservation.

        This is a fallback method for when structure information is unavailable.

        Args:
            translated_text: List of translated text for each page
            output_path: Path where the reconstructed file should be saved
            metadata: Optional metadata to include

        Returns:
            Path to the reconstructed document
        """
        try:
            output_path = self.prepare_output_path(output_path)

            # Create PDF document with default settings
            doc = SimpleDocTemplate(output_path, pagesize=letter)

            # Build document content
            story = []
            styles = getSampleStyleSheet()

            for page_idx, page_text in enumerate(translated_text):
                # Split into paragraphs
                paragraphs = page_text.split('\n\n')
                for para_text in paragraphs:
                    if para_text.strip():
                        para = Paragraph(para_text.strip(), styles['Normal'])
                        story.append(para)
                        story.append(Spacer(1, 0.2 * inch))

                # Add page break if not last page
                if page_idx < len(translated_text) - 1:
                    story.append(PageBreak())

            # Set metadata if provided
            if metadata:
                doc.title = metadata.get('title', '')
                doc.author = metadata.get('author', '')
                doc.subject = metadata.get('subject', '')

            # Build PDF
            doc.build(story)

            return output_path

        except Exception as e:
            raise Exception(f"Error creating simple PDF: {str(e)}")
