"""
Language detection utility for automatic source language identification.

Uses langdetect library to identify the language of text segments,
enabling multi-language document support without manual language selection.
"""

import logging
from typing import Optional, Dict, Tuple
from langdetect import detect, detect_langs, DetectorFactory
from langdetect.lang_detect_exception import LangDetectException

logger = logging.getLogger(__name__)

# Set seed for consistent results
DetectorFactory.seed = 0

# Language code mapping (ISO 639-1 to full names)
LANGUAGE_NAMES = {
    'en': 'English',
    'he': 'Hebrew',
    'ar': 'Arabic',
    'es': 'Spanish',
    'fr': 'French',
    'de': 'German',
    'it': 'Italian',
    'pt': 'Portuguese',
    'ru': 'Russian',
    'ja': 'Japanese',
    'ko': 'Korean',
    'zh-cn': 'Chinese (Simplified)',
    'zh-tw': 'Chinese (Traditional)',
    'hi': 'Hindi',
    'tr': 'Turkish',
    'pl': 'Polish',
    'nl': 'Dutch',
    'sv': 'Swedish',
    'da': 'Danish',
    'fi': 'Finnish',
    'no': 'Norwegian',
    'cs': 'Czech',
    'el': 'Greek',
    'th': 'Thai',
    'vi': 'Vietnamese',
    'id': 'Indonesian',
    'uk': 'Ukrainian',
    'ro': 'Romanian',
    'hu': 'Hungarian',
    'bg': 'Bulgarian',
    'hr': 'Croatian',
    'sk': 'Slovak',
    'sl': 'Slovenian',
    'et': 'Estonian',
    'lv': 'Latvian',
    'lt': 'Lithuanian',
    'sr': 'Serbian',
    'ca': 'Catalan',
    'fa': 'Persian',
    'ur': 'Urdu',
    'bn': 'Bengali',
    'ta': 'Tamil',
    'te': 'Telugu',
    'mr': 'Marathi',
    'pa': 'Punjabi',
    'sw': 'Swahili',
    'af': 'Afrikaans',
}


class LanguageDetector:
    """
    Automatic language detection for text segments.

    Uses langdetect library (port of Google's language-detection)
    to identify the source language of text. Supports 55+ languages.
    """

    def __init__(self, min_text_length: int = 10):
        """
        Initialize language detector.

        Args:
            min_text_length: Minimum text length for reliable detection
        """
        self.min_text_length = min_text_length

    def detect_language(
        self,
        text: str,
        default_language: str = 'en'
    ) -> Tuple[str, float]:
        """
        Detect the language of a text segment.

        Args:
            text: Text to analyze
            default_language: Fallback language if detection fails

        Returns:
            Tuple of (language_code, confidence)
            - language_code: ISO 639-1 language code (e.g., 'en', 'he', 'ar') - NEVER None
            - confidence: Confidence score (0.0 to 1.0)
        """
        # Ensure default_language is never None/empty
        if not default_language or not default_language.strip():
            default_language = 'en'

        # Clean and validate text
        text_clean = text.strip() if text else ""

        if not text_clean:
            logger.warning("Empty text provided for language detection")
            return (default_language, 0.0)

        # Check if text is pure numbers/punctuation (quick check)
        import re
        if re.match(r'^[\d\s\.,\-\+]+$', text_clean) or re.match(r'^[\W_]+$', text_clean):
            logger.debug(f"Text is pure numbers/punctuation, using default: {default_language}")
            return (default_language, 0.5)

        if len(text_clean) < self.min_text_length:
            logger.debug(
                f"Text too short for reliable detection ({len(text_clean)} chars), "
                f"using default: {default_language}"
            )
            return (default_language, 0.5)

        try:
            # Detect language with confidence scores
            detections = detect_langs(text_clean)

            if not detections:
                logger.warning("Language detection returned no results")
                return (default_language, 0.0)

            # Get top detection
            top_detection = detections[0]
            language_code = top_detection.lang
            confidence = top_detection.prob

            # Validate language_code is not None/empty
            if not language_code or not language_code.strip():
                logger.warning("Language detection returned empty code, using default")
                return (default_language, 0.0)

            # Note: Don't normalize here - let the translator handle normalization
            # This allows translators to distinguish between zh-cn and zh-tw if needed

            logger.debug(
                f"Detected language: {language_code} "
                f"({self.get_language_name(language_code)}) "
                f"with confidence {confidence:.2f}"
            )

            return (language_code, confidence)

        except LangDetectException as e:
            logger.warning(f"Language detection failed: {e}, using default: {default_language}")
            return (default_language, 0.0)

        except Exception as e:
            logger.error(f"Unexpected error in language detection: {e}", exc_info=True)
            return (default_language, 0.0)

    def detect_language_robust(
        self,
        text: str,
        default_language: str = 'en',
        min_confidence: float = 0.8,
        max_retries: int = 3
    ) -> Tuple[str, float]:
        """
        Detect language with robust retry logic for low-confidence results.

        If initial detection confidence is below min_confidence, tries multiple strategies:
        1. Re-run detection on cleaned text (remove special chars, extra whitespace)
        2. Try detection on first N characters (beginning often has clearer language)
        3. Try detection on multiple samples if text is long

        Args:
            text: Text to analyze
            default_language: Fallback language if detection fails
            min_confidence: Minimum confidence threshold (0.0 to 1.0)
            max_retries: Maximum number of retry attempts

        Returns:
            Tuple of (language_code, confidence) - language_code is NEVER None
        """
        # Ensure default_language is never None/empty
        if not default_language or not default_language.strip():
            default_language = 'en'

        # First attempt with original text
        lang_code, confidence = self.detect_language(text, default_language)

        # If confidence is good enough or text is too short, return immediately
        if confidence >= min_confidence or len(text.strip()) < self.min_text_length:
            return (lang_code, confidence)

        logger.info(
            f"Low confidence detection ({confidence:.2f}), attempting retry with "
            f"different strategies (threshold: {min_confidence})"
        )

        best_lang = lang_code
        best_confidence = confidence
        retry_count = 0

        # Strategy 1: Clean text more aggressively (remove numbers, punctuation)
        if retry_count < max_retries and best_confidence < min_confidence:
            retry_count += 1
            cleaned_text = self._clean_text_for_detection(text)
            if len(cleaned_text) >= self.min_text_length:
                lang_code, confidence = self.detect_language(cleaned_text, default_language)
                logger.debug(f"Retry {retry_count} (cleaned text): {lang_code} ({confidence:.2f})")
                if confidence > best_confidence:
                    best_lang = lang_code
                    best_confidence = confidence

        # Strategy 2: Try first portion of text (first 200 chars)
        if retry_count < max_retries and best_confidence < min_confidence and len(text) > 100:
            retry_count += 1
            sample_size = min(200, len(text))
            text_sample = text[:sample_size].strip()
            if len(text_sample) >= self.min_text_length:
                lang_code, confidence = self.detect_language(text_sample, default_language)
                logger.debug(f"Retry {retry_count} (first {sample_size} chars): {lang_code} ({confidence:.2f})")
                if confidence > best_confidence:
                    best_lang = lang_code
                    best_confidence = confidence

        # Strategy 3: Try middle portion of text
        if retry_count < max_retries and best_confidence < min_confidence and len(text) > 200:
            retry_count += 1
            mid_start = len(text) // 3
            mid_end = mid_start + min(200, len(text) // 3)
            text_sample = text[mid_start:mid_end].strip()
            if len(text_sample) >= self.min_text_length:
                lang_code, confidence = self.detect_language(text_sample, default_language)
                logger.debug(f"Retry {retry_count} (middle section): {lang_code} ({confidence:.2f})")
                if confidence > best_confidence:
                    best_lang = lang_code
                    best_confidence = confidence

        # Log final result
        if best_confidence >= min_confidence:
            logger.info(
                f"Robust detection succeeded: {best_lang} "
                f"({self.get_language_name(best_lang)}) "
                f"with confidence {best_confidence:.2f} after {retry_count} retries"
            )
        else:
            logger.warning(
                f"Robust detection still below threshold: {best_lang} "
                f"({best_confidence:.2f} < {min_confidence}) after {retry_count} retries"
            )

        # ===================================================================
        # FINAL VALIDATION: Ensure we NEVER return None or empty string
        # ===================================================================
        if not best_lang or best_lang.strip() == '':
            logger.warning(
                f"Detection returned empty language, using default: {default_language}"
            )
            best_lang = default_language
            best_confidence = 0.1

        return (best_lang, best_confidence)

    def _clean_text_for_detection(self, text: str) -> str:
        """
        Clean text for more accurate language detection.

        Removes numbers, excessive punctuation, and special characters
        that might interfere with detection.

        Args:
            text: Original text

        Returns:
            Cleaned text with only letters and basic punctuation
        """
        import re

        # Remove URLs
        text = re.sub(r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+', ' ', text)

        # Remove email addresses
        text = re.sub(r'\S+@\S+', ' ', text)

        # Remove numbers (but keep text)
        text = re.sub(r'\d+', ' ', text)

        # Remove excessive punctuation (keep basic ones)
        text = re.sub(r'[^\w\s\.,;:!?\-\'\"]+', ' ', text)

        # Remove excessive whitespace
        text = re.sub(r'\s+', ' ', text)

        return text.strip()

    def detect_language_batch(
        self,
        texts: list[str],
        default_language: str = 'en'
    ) -> list[Tuple[str, float]]:
        """
        Detect languages for a batch of text segments.

        Args:
            texts: List of text segments
            default_language: Fallback language if detection fails

        Returns:
            List of (language_code, confidence) tuples
        """
        results = []

        for text in texts:
            lang_code, confidence = self.detect_language(text, default_language)
            results.append((lang_code, confidence))

        return results

    def get_language_name(self, language_code: str) -> str:
        """
        Get the full language name from language code.

        Args:
            language_code: ISO 639-1 language code

        Returns:
            Full language name or the code if not found
        """
        return LANGUAGE_NAMES.get(language_code.lower(), language_code.upper())

    def detect_with_fallback(
        self,
        text: str,
        fallback_text: Optional[str] = None,
        default_language: str = 'en'
    ) -> Tuple[str, float]:
        """
        Detect language with fallback text if primary text is too short.

        Useful for short segments where you can use surrounding context
        for better detection.

        Args:
            text: Primary text to analyze
            fallback_text: Additional context text if primary is too short
            default_language: Fallback language if detection fails

        Returns:
            Tuple of (language_code, confidence)
        """
        # Try primary text first
        if len(text.strip()) >= self.min_text_length:
            return self.detect_language(text, default_language)

        # If primary is too short and we have fallback, combine them
        if fallback_text and len(fallback_text.strip()) > 0:
            combined_text = f"{text} {fallback_text}"
            logger.debug(
                f"Primary text too short, using combined text "
                f"({len(combined_text)} chars) for detection"
            )
            return self.detect_language(combined_text, default_language)

        # No reliable detection possible
        logger.debug(f"Insufficient text for detection, using default: {default_language}")
        return (default_language, 0.3)


# Global detector instance
_detector = None

def get_language_detector() -> LanguageDetector:
    """
    Get or create global language detector instance.

    Returns:
        LanguageDetector instance
    """
    global _detector
    if _detector is None:
        _detector = LanguageDetector()
    return _detector


def detect_text_language(
    text: str,
    default_language: str = 'en'
) -> Tuple[str, float]:
    """
    Convenience function to detect language of text.

    Args:
        text: Text to analyze
        default_language: Fallback language if detection fails

    Returns:
        Tuple of (language_code, confidence)
    """
    detector = get_language_detector()
    return detector.detect_language(text, default_language)


def get_language_display_name(language_code: str) -> str:
    """
    Get display name for language code.

    Args:
        language_code: ISO 639-1 language code

    Returns:
        Full language name
    """
    return LANGUAGE_NAMES.get(language_code.lower(), language_code.upper())
