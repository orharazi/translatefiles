"""
Color contrast utilities for ensuring text visibility.
Implements WCAG 2.1 contrast ratio calculation.
"""

import logging
from typing import Tuple

logger = logging.getLogger(__name__)


def hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    """
    Convert hex color to RGB tuple (0-255 range).

    Args:
        hex_color: Hex color string (e.g., '#FF0000')

    Returns:
        (r, g, b) tuple with values 0-255
    """
    if not hex_color or not hex_color.startswith('#'):
        return (0, 0, 0)  # Black default

    try:
        hex_color = hex_color.lstrip('#')
        r = int(hex_color[0:2], 16)
        g = int(hex_color[2:4], 16)
        b = int(hex_color[4:6], 16)
        return (r, g, b)
    except Exception as e:
        logger.debug(f"Failed to parse color {hex_color}: {e}")
        return (0, 0, 0)


def calculate_relative_luminance(rgb: Tuple[int, int, int]) -> float:
    """
    Calculate relative luminance according to WCAG formula.

    L = 0.2126 * R + 0.7152 * G + 0.0722 * B

    where R, G, B are gamma-corrected values.

    Args:
        rgb: RGB tuple (0-255 range)

    Returns:
        Relative luminance (0.0-1.0)
    """
    def gamma_correct(channel: int) -> float:
        """Apply gamma correction to a single color channel."""
        # Normalize to 0-1 range
        normalized = channel / 255.0

        # Apply gamma correction
        if normalized <= 0.03928:
            return normalized / 12.92
        else:
            return ((normalized + 0.055) / 1.055) ** 2.4

    r, g, b = rgb
    R = gamma_correct(r)
    G = gamma_correct(g)
    B = gamma_correct(b)

    # Calculate weighted luminance
    luminance = 0.2126 * R + 0.7152 * G + 0.0722 * B
    return luminance


def calculate_contrast_ratio(color1: Tuple[int, int, int], color2: Tuple[int, int, int]) -> float:
    """
    Calculate WCAG contrast ratio between two colors.

    Contrast ratio = (L1 + 0.05) / (L2 + 0.05)
    where L1 is the lighter color's luminance and L2 is the darker.

    Args:
        color1: First RGB color (0-255 range)
        color2: Second RGB color (0-255 range)

    Returns:
        Contrast ratio (1.0 to 21.0)
    """
    lum1 = calculate_relative_luminance(color1)
    lum2 = calculate_relative_luminance(color2)

    # Ensure L1 is the lighter color
    lighter = max(lum1, lum2)
    darker = min(lum1, lum2)

    contrast_ratio = (lighter + 0.05) / (darker + 0.05)
    return contrast_ratio


def get_contrasting_color(
    background_color: str,
    original_color: str,
    font_size: float,
    min_contrast: float = 4.5
) -> str:
    """
    Get a text color that contrasts well with the background.

    Strategy:
    1. Try original color - if it has good contrast, use it
    2. If original is light, try black
    3. If original is dark, try white
    4. If neither works, use black (most common case)

    Args:
        background_color: Background hex color (e.g., '#FFFFFF')
        original_color: Original text hex color (e.g., '#FF0000')
        font_size: Font size in points
        min_contrast: Minimum contrast ratio (default 4.5 for WCAG AA)

    Returns:
        Hex color string with good contrast
    """
    # Convert colors to RGB
    bg_rgb = hex_to_rgb(background_color)
    orig_rgb = hex_to_rgb(original_color)

    # Calculate original contrast
    orig_contrast = calculate_contrast_ratio(bg_rgb, orig_rgb)

    # Adjust minimum contrast based on font size
    if font_size >= 18:
        min_contrast = min(3.0, min_contrast)

    # If original color has good contrast, use it
    if orig_contrast >= min_contrast:
        logger.debug(f"Original color {original_color} has good contrast ({orig_contrast:.2f}:1)")
        return original_color

    # Try black
    black_rgb = (0, 0, 0)
    black_contrast = calculate_contrast_ratio(bg_rgb, black_rgb)

    # Try white
    white_rgb = (255, 255, 255)
    white_contrast = calculate_contrast_ratio(bg_rgb, white_rgb)

    # Choose the one with better contrast
    if black_contrast >= white_contrast:
        logger.debug(
            f"Using black text (contrast: {black_contrast:.2f}:1) "
            f"instead of original {original_color} (contrast: {orig_contrast:.2f}:1)"
        )
        return "#000000"
    else:
        logger.debug(
            f"Using white text (contrast: {white_contrast:.2f}:1) "
            f"instead of original {original_color} (contrast: {orig_contrast:.2f}:1)"
        )
        return "#FFFFFF"
