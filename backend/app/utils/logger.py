"""
Logging configuration for the translation service.
Provides structured logging with job-specific context.
"""

import logging
import sys
from typing import Optional
from pathlib import Path
from datetime import datetime


class JobContextFilter(logging.Filter):
    """Add job context to log records."""

    def __init__(self, job_id: Optional[str] = None):
        super().__init__()
        self.job_id = job_id

    def filter(self, record: logging.LogRecord) -> bool:
        """Add job_id to record if available."""
        record.job_id = self.job_id if self.job_id else "system"
        return True


class ColoredFormatter(logging.Formatter):
    """Colored log formatter for console output."""

    COLORS = {
        "DEBUG": "\033[36m",      # Cyan
        "INFO": "\033[32m",       # Green
        "WARNING": "\033[33m",    # Yellow
        "ERROR": "\033[31m",      # Red
        "CRITICAL": "\033[35m",   # Magenta
    }
    RESET = "\033[0m"

    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors."""
        log_color = self.COLORS.get(record.levelname, self.RESET)
        record.levelname = f"{log_color}{record.levelname}{self.RESET}"
        return super().format(record)


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[Path] = None,
    job_id: Optional[str] = None
) -> logging.Logger:
    """
    Setup application logging.

    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Optional file path for log output
        job_id: Optional job ID for context

    Returns:
        Configured logger instance
    """
    logger = logging.getLogger("translation_service")
    logger.setLevel(getattr(logging, log_level.upper()))

    # Remove existing handlers
    logger.handlers.clear()

    # Console handler with colors
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.DEBUG)
    console_formatter = ColoredFormatter(
        "[%(asctime)s] [%(levelname)s] [job:%(job_id)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )
    console_handler.setFormatter(console_formatter)
    console_handler.addFilter(JobContextFilter(job_id))
    logger.addHandler(console_handler)

    # File handler if specified
    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(
            "[%(asctime)s] [%(levelname)s] [job:%(job_id)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler.setFormatter(file_formatter)
        file_handler.addFilter(JobContextFilter(job_id))
        logger.addHandler(file_handler)

    return logger


def get_logger(job_id: Optional[str] = None) -> logging.Logger:
    """
    Get a logger instance with optional job context.

    Args:
        job_id: Optional job ID for context

    Returns:
        Logger instance
    """
    logger = logging.getLogger("translation_service")

    # If logger not configured, setup with defaults
    if not logger.handlers:
        setup_logging()

    # Add job context filter if provided
    if job_id:
        for handler in logger.handlers:
            # Remove old job filters
            handler.filters = [
                f for f in handler.filters
                if not isinstance(f, JobContextFilter)
            ]
            # Add new job filter
            handler.addFilter(JobContextFilter(job_id))

    return logger


# Initialize default logger
default_logger = setup_logging()
