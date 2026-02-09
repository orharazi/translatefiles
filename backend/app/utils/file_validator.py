"""
File validation utilities for upload handling.
"""

import os
import mimetypes
from pathlib import Path
from typing import Optional, Tuple
from fastapi import UploadFile, HTTPException
from app.models.job import JobType
from app.config import settings
from app.utils.logger import get_logger


logger = get_logger()


# Allowed file extensions and their corresponding MIME types
ALLOWED_FILE_TYPES = {
    JobType.PPTX: {
        "extensions": [".pptx"],
        "mime_types": [
            "application/vnd.openxmlformats-officedocument.presentationml.presentation"
        ]
    },
    JobType.PDF: {
        "extensions": [".pdf"],
        "mime_types": ["application/pdf"]
    },
    JobType.DOCX: {
        "extensions": [".docx"],
        "mime_types": [
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]
    }
}


def get_file_extension(filename: str) -> str:
    """
    Get normalized file extension.

    Args:
        filename: Name of the file

    Returns:
        Lowercase file extension including dot (e.g., '.pptx')
    """
    return Path(filename).suffix.lower()


def get_mime_type(filename: str) -> Optional[str]:
    """
    Get MIME type for a file.

    Args:
        filename: Name of the file

    Returns:
        MIME type string or None
    """
    mime_type, _ = mimetypes.guess_type(filename)
    return mime_type


def determine_file_type(filename: str, content_type: Optional[str] = None) -> JobType:
    """
    Determine the file type based on extension and MIME type.

    Args:
        filename: Name of the file
        content_type: Optional MIME type from upload

    Returns:
        JobType enum value

    Raises:
        HTTPException: If file type is not supported
    """
    extension = get_file_extension(filename)
    mime_type = content_type or get_mime_type(filename)

    for job_type, config in ALLOWED_FILE_TYPES.items():
        if extension in config["extensions"]:
            # Extension matches, verify MIME type if available
            if mime_type and mime_type not in config["mime_types"]:
                logger.warning(
                    f"Extension {extension} matches {job_type.value} but "
                    f"MIME type {mime_type} does not match expected types"
                )
            return job_type

    # No matching type found
    allowed_extensions = []
    for config in ALLOWED_FILE_TYPES.values():
        allowed_extensions.extend(config["extensions"])

    raise HTTPException(
        status_code=400,
        detail={
            "code": "INVALID_FILE_TYPE",
            "message": "File type not supported",
            "details": f"Allowed extensions: {', '.join(allowed_extensions)}"
        }
    )


def validate_file_size(file_size: int, file_type: JobType) -> None:
    """
    Validate file size against limits.

    Args:
        file_size: Size of file in bytes
        file_type: Type of the file

    Raises:
        HTTPException: If file size exceeds limits
    """
    # All file types use the same max size
    max_size = settings.upload_max_size
    max_size_mb = max_size // (1024 * 1024)

    if file_size > max_size:
        actual_size_mb = file_size / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail={
                "code": "FILE_TOO_LARGE",
                "message": f"File size exceeds maximum allowed size",
                "details": (
                    f"File size: {actual_size_mb:.2f}MB, "
                    f"Maximum: {max_size_mb}MB"
                )
            }
        )

    if file_size == 0:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "EMPTY_FILE",
                "message": "File is empty",
                "details": "File size is 0 bytes"
            }
        )


def validate_file_type(filename: str, content_type: Optional[str] = None) -> JobType:
    """
    Validate file type and return JobType.

    Args:
        filename: Name of the file
        content_type: Optional MIME type

    Returns:
        JobType enum value

    Raises:
        HTTPException: If file type validation fails
    """
    try:
        return determine_file_type(filename, content_type)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error validating file type: {str(e)}")
        raise HTTPException(
            status_code=400,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "Failed to validate file type",
                "details": str(e)
            }
        )


async def validate_upload_file(file: UploadFile) -> Tuple[JobType, int]:
    """
    Validate an uploaded file.

    Args:
        file: FastAPI UploadFile object

    Returns:
        Tuple of (JobType, file_size)

    Raises:
        HTTPException: If validation fails
    """
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "NO_FILENAME",
                "message": "File must have a filename",
                "details": "Uploaded file has no filename"
            }
        )

    # Validate file type
    file_type = validate_file_type(file.filename, file.content_type)

    # Get file size
    file.file.seek(0, os.SEEK_END)
    file_size = file.file.tell()
    file.file.seek(0)  # Reset file pointer

    # Validate file size
    validate_file_size(file_size, file_type)

    logger.info(
        f"File validation passed: {file.filename} "
        f"(type: {file_type.value}, size: {file_size} bytes)"
    )

    return file_type, file_size


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent path traversal and other issues.

    Args:
        filename: Original filename

    Returns:
        Sanitized filename
    """
    # Get just the filename without any path components
    filename = os.path.basename(filename)

    # Remove or replace potentially dangerous characters
    dangerous_chars = ['/', '\\', '..', '<', '>', ':', '"', '|', '?', '*']
    for char in dangerous_chars:
        filename = filename.replace(char, '_')

    # Ensure filename is not empty after sanitization
    if not filename or filename == '.':
        filename = 'unnamed_file'

    return filename
