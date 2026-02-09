"""
Global error handling middleware for FastAPI.
"""

import traceback
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.utils.logger import get_logger


logger = get_logger()


async def validation_exception_handler(
    request: Request,
    exc: RequestValidationError
) -> JSONResponse:
    """
    Handle validation errors from Pydantic models.

    Args:
        request: FastAPI request
        exc: Validation error exception

    Returns:
        JSON response with validation error details
    """
    errors = exc.errors()
    error_details = []

    for error in errors:
        field = ".".join(str(loc) for loc in error["loc"])
        error_details.append({
            "field": field,
            "message": error["msg"],
            "type": error["type"]
        })

    logger.warning(f"Validation error on {request.url.path}: {error_details}")

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "success": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": error_details
            }
        }
    )


async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException
) -> JSONResponse:
    """
    Handle HTTP exceptions.

    Args:
        request: FastAPI request
        exc: HTTP exception

    Returns:
        JSON response with error details
    """
    # If detail is already a dict (from our custom exceptions), use it
    if isinstance(exc.detail, dict):
        error = exc.detail
    else:
        # Convert string detail to standard format
        error = {
            "code": "HTTP_ERROR",
            "message": str(exc.detail),
            "details": None
        }

    logger.warning(
        f"HTTP {exc.status_code} on {request.url.path}: {error.get('message')}"
    )

    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error": error
        }
    )


async def general_exception_handler(
    request: Request,
    exc: Exception
) -> JSONResponse:
    """
    Handle unexpected exceptions.

    Args:
        request: FastAPI request
        exc: Exception

    Returns:
        JSON response with error details
    """
    # Log full traceback for debugging
    logger.error(
        f"Unhandled exception on {request.url.path}: {str(exc)}\n"
        f"{traceback.format_exc()}"
    )

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error": {
                "code": "INTERNAL_ERROR",
                "message": "An unexpected error occurred",
                "details": str(exc) if logger.level <= 10 else None  # Only in debug
            }
        }
    )
