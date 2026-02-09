"""
Translation errors and exceptions.
"""


class TranslationError(Exception):
    """Base exception for translation errors."""
    pass


class AIServiceError(TranslationError):
    """Error communicating with AI service."""
    pass


class RateLimitExceeded(AIServiceError):
    """Rate limit exceeded for AI service."""
    pass
