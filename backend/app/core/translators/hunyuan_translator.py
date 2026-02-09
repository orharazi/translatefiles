"""
Hunyuan Translator - Translation interface using Tencent's Hunyuan-MT-7B model.

Provides HunyuanTranslator class that handles text translation using
Tencent's Hunyuan-MT-7B via HuggingFace Inference Endpoint (OpenAI-compatible API).

The model won 30 out of 31 WMT25 competition categories and supports
36 languages with superior translation quality.
"""

from typing import Optional, Dict, Any
from dataclasses import dataclass
import structlog

logger = structlog.get_logger(__name__)


@dataclass
class TranslationConfig:
    """
    Configuration for translation requests.

    Attributes:
        source_language: Source language code (e.g., 'en', 'es')
        target_language: Target language code (e.g., 'fr', 'de')
        preserve_formatting: Whether to preserve text formatting (default: True)
        previous_context: Previous translation context for continuity (optional)
    """
    source_language: str
    target_language: str
    preserve_formatting: bool = True
    previous_context: Optional[str] = None


# Hunyuan-MT-7B supported languages (36 total)
HUNYUAN_LANGUAGE_CODES = {
    'zh': 'Chinese',
    'zh-hans': 'Chinese (Simplified)',
    'zh-hant': 'Chinese (Traditional)',
    'en': 'English',
    'fr': 'French',
    'pt': 'Portuguese',
    'es': 'Spanish',
    'ja': 'Japanese',
    'tr': 'Turkish',
    'ru': 'Russian',
    'ar': 'Arabic',
    'ko': 'Korean',
    'th': 'Thai',
    'it': 'Italian',
    'de': 'German',
    'vi': 'Vietnamese',
    'ms': 'Malay',
    'id': 'Indonesian',
    'tl': 'Filipino',
    'hi': 'Hindi',
    'pl': 'Polish',
    'cs': 'Czech',
    'nl': 'Dutch',
    'km': 'Khmer',
    'my': 'Burmese',
    'fa': 'Persian',
    'gu': 'Gujarati',
    'ur': 'Urdu',
    'te': 'Telugu',
    'mr': 'Marathi',
    'he': 'Hebrew',
    'bn': 'Bengali',
    'ta': 'Tamil',
    'uk': 'Ukrainian',
    'bo': 'Tibetan',
    'kk': 'Kazakh',
    'mn': 'Mongolian'
}

# Language code normalization (map common codes to Hunyuan format)
LANGUAGE_CODE_NORMALIZATION = {
    'chinese': 'zh',
    'english': 'en',
    'french': 'fr',
    'portuguese': 'pt',
    'spanish': 'es',
    'japanese': 'ja',
    'turkish': 'tr',
    'russian': 'ru',
    'arabic': 'ar',
    'korean': 'ko',
    'thai': 'th',
    'italian': 'it',
    'german': 'de',
    'vietnamese': 'vi',
    'malay': 'ms',
    'indonesian': 'id',
    'filipino': 'tl',
    'hindi': 'hi',
    'polish': 'pl',
    'czech': 'cs',
    'dutch': 'nl',
    'khmer': 'km',
    'burmese': 'my',
    'persian': 'fa',
    'gujarati': 'gu',
    'urdu': 'ur',
    'telugu': 'te',
    'marathi': 'mr',
    'hebrew': 'he',
    'bengali': 'bn',
    'tamil': 'ta',
    'ukrainian': 'uk',
    'tibetan': 'bo',
    'kazakh': 'kk',
    'mongolian': 'mn',
    # Frontend/langdetect code mappings
    'zh-tw': 'zh-hant',  # Traditional Chinese
    'zh-cn': 'zh-hans',  # Simplified Chinese
    # Unsupported languages -> English fallback
    'no': 'en',  # Norwegian -> English
    'sv': 'en',  # Swedish -> English
    'da': 'en',  # Danish -> English
    'fi': 'en',  # Finnish -> English
    'el': 'en',  # Greek -> English
    'ro': 'en',  # Romanian -> English
    'hu': 'en',  # Hungarian -> English
    'bg': 'en',  # Bulgarian -> English
    'hr': 'en',  # Croatian -> English
    'sk': 'en',  # Slovak -> English
    'sl': 'en',  # Slovenian -> English
    'et': 'en',  # Estonian -> English
    'lv': 'en',  # Latvian -> English
    'lt': 'en',  # Lithuanian -> English
    'sr': 'en',  # Serbian -> English
    'ca': 'en',  # Catalan -> English
    'pa': 'en',  # Punjabi -> English
    'sw': 'en',  # Swahili -> English
    'af': 'en',  # Afrikaans -> English
}


class HunyuanTranslator:
    """
    Translator using Tencent's Hunyuan-MT-7B model via HuggingFace Inference Endpoint.

    Uses OpenAI-compatible API for translation with the state-of-the-art
    WMT25-winning model.

    Supported Languages: 36 major languages
    Quality: State-of-the-art (WMT25 winner)
    """

    # Class-level constant for easy access
    HUNYUAN_LANGUAGE_CODES = HUNYUAN_LANGUAGE_CODES

    @staticmethod
    def is_language_supported(language: str) -> bool:
        """
        Check if a language is supported by Hunyuan.

        Args:
            language: Language code or name

        Returns:
            True if supported, False otherwise
        """
        if not language:
            return False

        language_lower = language.lower().strip()

        # Check direct code match
        if language_lower in HUNYUAN_LANGUAGE_CODES:
            return True

        # Check normalization map
        if language_lower in LANGUAGE_CODE_NORMALIZATION:
            normalized = LANGUAGE_CODE_NORMALIZATION[language_lower]
            return normalized in HUNYUAN_LANGUAGE_CODES

        # Check language name match
        for code, name in HUNYUAN_LANGUAGE_CODES.items():
            if name.lower() == language_lower:
                return True

        return False

    def __init__(
        self,
        model_name: Optional[str] = None,
        api_token: Optional[str] = None,
        endpoint_url: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        top_k: Optional[int] = None,
        repetition_penalty: Optional[float] = None,
        presence_penalty: Optional[float] = None,
        frequency_penalty: Optional[float] = None
    ):
        """
        Initialize Hunyuan translator with HuggingFace Inference Endpoint.

        Args:
            model_name: HuggingFace model identifier (defaults to settings.hunyuan_model)
            api_token: HuggingFace API token (required)
            endpoint_url: HuggingFace Inference Endpoint URL (required)
            max_tokens: Maximum tokens to generate (defaults to settings.hunyuan_max_tokens)
            temperature: Temperature for sampling (defaults to settings.hunyuan_temperature)
            top_p: Top-p sampling parameter (defaults to settings.hunyuan_top_p)
            top_k: Top-k sampling parameter (defaults to settings.hunyuan_top_k)
            repetition_penalty: Repetition penalty (defaults to settings.hunyuan_repetition_penalty)
            presence_penalty: Presence penalty (defaults to settings.hunyuan_presence_penalty)
            frequency_penalty: Frequency penalty (defaults to settings.hunyuan_frequency_penalty)

        Raises:
            ValueError: If required parameters are missing
        """
        # Use settings if not explicitly provided
        from app.config import settings

        if model_name is None:
            model_name = settings.hunyuan_model

        self.model_name = model_name
        self.api_token = api_token
        self.endpoint_url = endpoint_url

        # API parameters with defaults from settings
        self.max_tokens = max_tokens if max_tokens is not None else settings.hunyuan_max_tokens
        self.temperature = temperature if temperature is not None else settings.hunyuan_temperature
        self.top_p = top_p if top_p is not None else settings.hunyuan_top_p
        self.top_k = top_k if top_k is not None else settings.hunyuan_top_k
        self.repetition_penalty = repetition_penalty if repetition_penalty is not None else settings.hunyuan_repetition_penalty
        self.presence_penalty = presence_penalty if presence_penalty is not None else settings.hunyuan_presence_penalty
        self.frequency_penalty = frequency_penalty if frequency_penalty is not None else settings.hunyuan_frequency_penalty

        # OpenAI client for inference API
        self.client = None

        # Validate required parameters
        if not endpoint_url:
            logger.error(
                "inference_endpoint_missing",
                message="HUNYUAN_ENDPOINT_URL is required"
            )
            raise ValueError("HUNYUAN_ENDPOINT_URL must be set")

        if not api_token:
            logger.error(
                "api_token_missing",
                message="HUNYUAN_TOKEN is required"
            )
            raise ValueError("HUNYUAN_TOKEN must be set")

        logger.info(
            "using_hunyuan_inference_endpoint",
            endpoint_url=endpoint_url,
            model=model_name
        )
        self._init_openai_client()

    def _init_openai_client(self):
        """Initialize OpenAI client for HuggingFace Inference Endpoint."""
        try:
            from openai import OpenAI

            self.client = OpenAI(
                base_url=self.endpoint_url,
                api_key=self.api_token
            )

            logger.info(
                "openai_client_initialized",
                endpoint=self.endpoint_url
            )
        except ImportError:
            logger.error(
                "openai_package_missing",
                message="openai package is required. Install with: pip install openai"
            )
            raise
        except Exception as e:
            logger.error(
                "failed_to_init_openai_client",
                error=str(e),
                endpoint_url=self.endpoint_url
            )
            raise

    async def translate(
        self,
        text: str,
        config: "TranslationConfig"
    ) -> Dict[str, Any]:
        """
        Translate text using Hunyuan model via API.

        Args:
            text: Text to translate
            config: Translation configuration

        Returns:
            Dictionary containing:
                - translated_text: The translated text
                - summary: Brief summary for context passing
                - source_language: Normalized source language
                - target_language: Normalized target language
                - input_tokens: Number of input tokens
                - output_tokens: Number of output tokens
                - cost: Estimated cost

        Raises:
            ValueError: If languages are invalid or unsupported
        """
        if not text or not text.strip():
            logger.warning("translate_called_with_empty_text")
            return {
                "translated_text": "",
                "summary": "",
                "source_language": config.source_language,
                "target_language": config.target_language,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0
            }

        # Normalize and validate language codes
        source_lang = self._normalize_language(config.source_language)
        target_lang = self._normalize_language(config.target_language)

        if not source_lang or source_lang not in HUNYUAN_LANGUAGE_CODES:
            supported_langs = ', '.join(sorted(HUNYUAN_LANGUAGE_CODES.keys()))
            raise ValueError(
                f"Unsupported source language: {config.source_language}. "
                f"Hunyuan supports: {supported_langs}"
            )

        if not target_lang or target_lang not in HUNYUAN_LANGUAGE_CODES:
            supported_langs = ', '.join(sorted(HUNYUAN_LANGUAGE_CODES.keys()))
            raise ValueError(
                f"Unsupported target language: {config.target_language}. "
                f"Hunyuan supports: {supported_langs}"
            )

        logger.info(
            "translation_started",
            source_language=source_lang,
            target_language=target_lang,
            text_length=len(text)
        )

        try:
            # Translate using HuggingFace Inference Endpoint
            translated_text, input_tokens, output_tokens = await self._translate_with_api(
                text, source_lang, target_lang
            )

            # Generate summary for context
            summary = self._generate_summary(translated_text)

            result = {
                "translated_text": translated_text,
                "summary": summary,
                "source_language": config.source_language,
                "target_language": config.target_language,
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost": 0.0  # Cost tracking can be added later
            }

            logger.info(
                "translation_completed",
                source_language=source_lang,
                target_language=target_lang,
                original_length=len(text),
                translated_length=len(translated_text),
                input_tokens=input_tokens,
                output_tokens=output_tokens
            )

            return result

        except Exception as e:
            logger.error(
                "translation_failed",
                error=str(e),
                source_language=source_lang,
                target_language=target_lang,
                exc_info=True
            )
            raise

    async def _translate_with_api(self, text: str, source_lang: str, target_lang: str) -> tuple[str, int, int]:
        """
        Translate using HuggingFace Inference Endpoint (OpenAI-compatible API).

        Args:
            text: Text to translate
            source_lang: Source language code
            target_lang: Target language code

        Returns:
            Tuple of (translated_text, input_tokens, output_tokens)

        Raises:
            Exception: If API call fails
        """
        if self.client is None:
            self._init_openai_client()

        # Build the prompt
        prompt = self._build_api_prompt(text, source_lang, target_lang)

        logger.debug(
            "calling_inference_endpoint",
            source_lang=source_lang,
            target_lang=target_lang,
            text_length=len(text),
            prompt_length=len(prompt)
        )

        try:
            # Build API parameters - only use OpenAI-compatible parameters
            # Note: top_k and repetition_penalty are NOT supported by OpenAI-compatible endpoints
            api_params = {
                "model": self.model_name,
                "messages": [
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                "max_tokens": self.max_tokens,
                "temperature": self.temperature,
                "top_p": self.top_p,
            }

            # Add optional parameters (only standard OpenAI parameters)
            if self.presence_penalty is not None and self.presence_penalty != 0.0:
                api_params["presence_penalty"] = self.presence_penalty
            if self.frequency_penalty is not None and self.frequency_penalty != 0.0:
                api_params["frequency_penalty"] = self.frequency_penalty

            # Call the API using OpenAI client
            response = self.client.chat.completions.create(**api_params)

            # Extract the translation
            translated_text = response.choices[0].message.content.strip()

            # Clean up the translation output (pass original text to detect unwanted additions)
            translated_text = self._clean_translation_output(translated_text, original_text=text)

            # Length validation - check if translation is suspiciously long
            original_length = len(text)
            translated_length = len(translated_text)
            if translated_length > original_length * 2:
                logger.warning(
                    "translation_length_suspicious",
                    source_lang=source_lang,
                    target_lang=target_lang,
                    original_length=original_length,
                    translated_length=translated_length,
                    expansion_ratio=round(translated_length / original_length, 2),
                    message="Translation is more than 2x the original length - may contain unwanted content"
                )

            # Get token counts from usage
            input_tokens = response.usage.prompt_tokens if response.usage else 0
            output_tokens = response.usage.completion_tokens if response.usage else 0

            logger.debug(
                "inference_endpoint_response",
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                translation_length=len(translated_text)
            )

            return translated_text, input_tokens, output_tokens

        except Exception as e:
            logger.error(
                "inference_endpoint_error",
                error=str(e),
                source_lang=source_lang,
                target_lang=target_lang,
                exc_info=True
            )
            raise

    def _build_api_prompt(self, text: str, source_lang: str, target_lang: str) -> str:
        """
        Build prompt for API translation using EXACT official Hunyuan-MT-7B templates.

        CRITICAL: Use SIMPLE prompts from the official documentation. The model is designed
        to translate without explanation. Complex instructions (like preventing ellipsis,
        asking for brevity, etc.) may be TRANSLATED instead of FOLLOWED, causing the model
        to return the instructions in the target language instead of translating the text.

        Official templates:
        - For ZH<=>XX: "把下面的文本翻译成{target}。\n\n{text}"
        - For XX<=>XX: "Translate the following segment into {target}, without additional explanation.\n\n{text}"

        Args:
            text: Text to translate
            source_lang: Source language code
            target_lang: Target language code

        Returns:
            Formatted prompt string
        """
        target_name = HUNYUAN_LANGUAGE_CODES.get(target_lang, target_lang)

        # Check if translation involves Chinese
        chinese_codes = {'zh', 'zh-hans', 'zh-hant', 'zh-cn', 'zh-tw'}
        involves_chinese = source_lang in chinese_codes or target_lang in chinese_codes

        if involves_chinese:
            # Use Chinese template for ZH<=>XX translations (EXACT from documentation)
            # Keep it simple - complex instructions may be translated instead of followed!
            prompt = f"""把下面的文本翻译成{target_name}。

{text}"""
        else:
            # Use English template for XX<=>XX translations (EXACT from documentation)
            # Keep it simple - complex instructions may be translated instead of followed!
            prompt = f"""Translate the following segment into {target_name}, without additional explanation.

{text}"""

        return prompt

    def _clean_translation_output(self, text: str, original_text: Optional[str] = None) -> str:
        """
        Clean up translation output by removing unwanted wrapper characters and explanatory additions.

        Args:
            text: Raw translation output
            original_text: Original text (optional) - used to detect unwanted additions

        Returns:
            Cleaned translation text
        """
        if not text:
            return text

        # Strip whitespace
        cleaned = text.strip()

        # Remove surrounding quotes (single or double)
        # Handle cases like: "translation", 'translation', "translation', etc.
        quote_pairs = [('"""', '"""'), ('```', '```'), ('"', '"'), ("'", "'"), ('「', '」'), ('『', '』')]

        for start_quote, end_quote in quote_pairs:
            if cleaned.startswith(start_quote) and cleaned.endswith(end_quote):
                cleaned = cleaned[len(start_quote):-len(end_quote)].strip()
                break

        # Remove single leading/trailing quotes that might remain
        if len(cleaned) >= 2:
            if (cleaned[0] == '"' and cleaned[-1] == '"') or \
               (cleaned[0] == "'" and cleaned[-1] == "'") or \
               (cleaned[0] == '「' and cleaned[-1] == '」') or \
               (cleaned[0] == '『' and cleaned[-1] == '』'):
                cleaned = cleaned[1:-1].strip()

        # Remove explanatory parenthetical additions that weren't in the original
        # Example: "כבר משתמשים ב-AI (AI – Artificial Intelligence)" → "כבר משתמשים ב-AI"
        if original_text and '(' not in original_text and '（' not in original_text:
            # Original text has no parentheses, so remove any from translation
            # This removes additions like "(AI – Artificial Intelligence)" or "(abbreviation explanation)"
            import re
            # Remove both Western () and full-width （） parentheses with their content
            cleaned = re.sub(r'\s*\([^)]+\)\s*', ' ', cleaned)  # Western parentheses
            cleaned = re.sub(r'\s*（[^）]+）\s*', ' ', cleaned)  # Full-width parentheses
            cleaned = ' '.join(cleaned.split())  # Normalize whitespace

        # Remove trailing ellipsis if not present in original text
        # The model sometimes adds "..." to indicate continuation, but we don't want that
        if original_text:
            original_has_ellipsis = original_text.rstrip().endswith('...') or original_text.rstrip().endswith('…')
            if not original_has_ellipsis:
                # Remove trailing ellipsis (both three dots and Unicode ellipsis character)
                cleaned = cleaned.rstrip()
                if cleaned.endswith('...'):
                    cleaned = cleaned[:-3].rstrip()
                elif cleaned.endswith('…'):
                    cleaned = cleaned[:-1].rstrip()

        return cleaned

    def _normalize_language(self, language: str) -> Optional[str]:
        """
        Normalize language code to Hunyuan format.

        Args:
            language: Language code or name

        Returns:
            Normalized language code or None if not supported
        """
        if not language:
            return None

        language_lower = language.lower().strip()

        # Check if already a valid code
        if language_lower in HUNYUAN_LANGUAGE_CODES:
            return language_lower

        # Check normalization map
        if language_lower in LANGUAGE_CODE_NORMALIZATION:
            return LANGUAGE_CODE_NORMALIZATION[language_lower]

        # Check if it's a language name
        for code, name in HUNYUAN_LANGUAGE_CODES.items():
            if name.lower() == language_lower:
                return code

        logger.warning(
            "language_not_supported_by_hunyuan",
            language=language,
            supported_codes=list(HUNYUAN_LANGUAGE_CODES.keys())[:10]
        )

        return None

    def _generate_summary(self, text: str, max_length: int = 200) -> str:
        """
        Generate a brief summary for context passing.

        Args:
            text: Text to summarize
            max_length: Maximum length of summary

        Returns:
            Summarized text
        """
        if len(text) <= max_length:
            return text
        return text[:max_length] + "..."
