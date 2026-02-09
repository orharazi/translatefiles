"""
Health check endpoint for monitoring service status.
"""

from datetime import datetime
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.models.schemas import HealthResponse
from app.services.job_service import get_db
from app.config import settings
from app.services.storage_service import get_storage_service, StorageService
from app.utils.logger import get_logger


logger = get_logger()
router = APIRouter(tags=["health"])


def check_database(db: Session) -> str:
    """
    Check database connectivity.

    Args:
        db: Database session

    Returns:
        Status string
    """
    try:
        db.execute(text("SELECT 1"))
        return "connected"
    except Exception as e:
        logger.error(f"Database check failed: {str(e)}")
        return "disconnected"


def check_redis() -> str:
    """
    Check Redis connectivity.

    Returns:
        Status string
    """
    try:
        import redis
        r = redis.from_url(settings.redis_url)
        r.ping()
        return "connected"
    except Exception as e:
        logger.error(f"Redis check failed: {str(e)}")
        return "disconnected"


def check_storage(storage: StorageService) -> str:
    """
    Check storage availability.

    Args:
        storage: Storage service

    Returns:
        Status string
    """
    try:
        # Check if directories are accessible
        if not storage.upload_dir.exists():
            return "unavailable"
        if not storage.processed_dir.exists():
            return "unavailable"
        return "available"
    except Exception as e:
        logger.error(f"Storage check failed: {str(e)}")
        return "unavailable"


@router.get("/health", response_model=HealthResponse)
async def health_check(
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage_service)
) -> HealthResponse:
    """
    Health check endpoint.

    Returns service status and component health.
    """
    services = {
        "database": check_database(db),
        "redis": check_redis(),
        "storage": check_storage(storage)
    }

    # Determine overall status
    all_healthy = all(
        status in ["connected", "available"]
        for status in services.values()
    )
    overall_status = "healthy" if all_healthy else "degraded"

    return HealthResponse(
        status=overall_status,
        timestamp=datetime.utcnow(),
        version="1.0.0",
        services=services
    )


@router.get("/health/storage", tags=["health"])
async def storage_stats(
    storage: StorageService = Depends(get_storage_service)
) -> dict:
    """
    Get storage statistics.

    Returns detailed storage information.
    """
    return storage.get_storage_stats()
