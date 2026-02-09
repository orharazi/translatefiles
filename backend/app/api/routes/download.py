"""
Download endpoint for retrieving translated files.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.models.job import JobStatus
from app.services.job_service import get_db, get_job_service, JobService
from app.services.storage_service import get_storage_service, StorageService
from app.utils.logger import get_logger
import os


logger = get_logger()
router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}/download")
async def download_file(
    job_id: str,
    version: Optional[int] = Query(None, description="Version number to download (defaults to latest)"),
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage_service)
) -> FileResponse:
    """
    Download the translated file for a completed job.

    **Path Parameters**:
    - job_id: Unique job identifier

    **Query Parameters**:
    - version: Optional version number to download (1, 2, 3, etc.)
      - If not specified, downloads the latest version
      - Version 1 is the original translation
      - Higher versions are regenerated files

    **Response**:
    - Binary file stream with appropriate content-type header

    **Errors**:
    - 404: Job not found or version not found
    - 400: Job not completed yet or invalid version
    - 410: File expired and no longer available
    - 500: File not found or other error

    **Examples**:
    ```
    GET /api/v1/jobs/abc-123/download           # Downloads latest version
    GET /api/v1/jobs/abc-123/download?version=1 # Downloads version 1
    GET /api/v1/jobs/abc-123/download?version=2 # Downloads version 2
    ```
    """
    job_service = get_job_service(db)

    # Get job
    job = job_service.get_job_or_404(job_id)

    # Check if job is completed
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "JOB_NOT_COMPLETED",
                "message": "Job is not completed yet",
                "details": f"Current status: {job.status.value}"
            }
        )

    # Determine which file to download
    file_path = None
    file_name = None

    if version is not None:
        # Download specific version
        versions = job.get_versions()

        if not versions:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "NO_VERSIONS",
                    "message": "No versions available for this job",
                    "details": "Job may have been created before versioning was implemented"
                }
            )

        # Find the requested version
        version_info = None
        for v in versions:
            if v['version'] == version:
                version_info = v
                break

        if not version_info:
            available_versions = [v['version'] for v in versions]
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "VERSION_NOT_FOUND",
                    "message": f"Version {version} not found",
                    "details": f"Available versions: {available_versions}"
                }
            )

        file_path = version_info['file_path']
        file_name = version_info['file_name']
        logger.info(f"Downloading version {version} for job {job_id}: {file_path}")

    else:
        # Download latest version (default)
        if not job.output_path:
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "NO_OUTPUT_FILE",
                    "message": "Output file path not set",
                    "details": "Job completed but output path is missing"
                }
            )

        file_path = job.output_path
        file_name = os.path.basename(file_path)
        logger.info(f"Downloading latest version (v{job.current_version}) for job {job_id}: {file_path}")

    # Check if file exists
    if not storage.file_exists(file_path):
        # Check if expired
        if job.is_expired:
            raise HTTPException(
                status_code=410,
                detail={
                    "code": "FILE_EXPIRED",
                    "message": "File has expired",
                    "details": f"Files are kept for 24 hours after job completion"
                }
            )
        else:
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "FILE_NOT_FOUND",
                    "message": "Output file not found",
                    "details": f"The translated file is missing: {file_path}"
                }
            )

    # Determine media type based on file extension
    media_type_map = {
        ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/mp4",
        ".flac": "audio/flac",
        ".ogg": "audio/ogg"
    }

    # Get file extension
    from pathlib import Path
    file_ext = Path(file_path).suffix.lower()
    media_type = media_type_map.get(file_ext, "application/octet-stream")

    # Use the file name from version info or generate one
    if not file_name:
        file_name = os.path.basename(file_path)

    logger.info(f"Serving download for job {job_id}: {file_name}")

    return FileResponse(
        path=file_path,
        media_type=media_type,
        filename=file_name,
        headers={
            "Content-Disposition": f'attachment; filename="{file_name}"'
        }
    )
