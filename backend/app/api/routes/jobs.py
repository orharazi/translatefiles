"""
Job management endpoints for querying and managing translation jobs.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.models.schemas import (
    JobResponse,
    JobStatusResponse,
    JobListResponse,
    TranslationDataResponse,
    SuccessResponse,
    SegmentUpdateRequest,
    SegmentUpdateResponse,
    FileRegenerateResponse
)
from app.models.job import JobStatus
from app.services.job_service import get_db, get_job_service, JobService
from app.services.storage_service import get_storage_service, StorageService
from app.utils.logger import get_logger


logger = get_logger()
router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("", response_model=JobListResponse)
async def list_jobs(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    status: Optional[str] = Query(None, description="Filter by status"),
    db: Session = Depends(get_db)
) -> JobListResponse:
    """
    List all translation jobs with pagination.

    **Query Parameters**:
    - page: Page number (starts at 1)
    - page_size: Number of jobs per page (1-100)
    - status: Optional filter by status (pending, processing, completed, failed, cancelled)

    **Response**:
    - jobs: List of job objects
    - total: Total number of jobs
    - page: Current page number
    - page_size: Items per page
    - total_pages: Total number of pages
    """
    job_service = get_job_service(db)

    # Validate and convert status filter
    status_filter = None
    if status:
        try:
            status_filter = JobStatus(status.lower())
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail={
                    "code": "INVALID_STATUS",
                    "message": f"Invalid status: {status}",
                    "details": f"Valid statuses: {', '.join([s.value for s in JobStatus])}"
                }
            )

    # Fetch jobs
    jobs, total = job_service.get_all_jobs(
        page=page,
        page_size=page_size,
        status=status_filter
    )

    # Calculate total pages
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    # Convert to response models
    job_responses = [
        JobResponse.from_orm(job) for job in jobs
    ]

    return JobListResponse(
        jobs=job_responses,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    db: Session = Depends(get_db)
) -> JobResponse:
    """
    Get detailed information about a specific job.

    **Path Parameters**:
    - job_id: Unique job identifier

    **Response**:
    - Complete job details including status, progress, and file information
    """
    job_service = get_job_service(db)
    job = job_service.get_job_or_404(job_id)

    logger.info(f"Retrieved job details: {job_id}")
    return JobResponse.from_orm(job)


@router.get("/{job_id}/status", response_model=JobStatusResponse)
async def get_job_status(
    job_id: str,
    db: Session = Depends(get_db)
) -> JobStatusResponse:
    """
    Get current status and progress of a job.

    **Path Parameters**:
    - job_id: Unique job identifier

    **Response**:
    - id: Job identifier
    - status: Current status
    - progress: Progress percentage (0-100)
    - error_message: Error message if failed

    This endpoint is optimized for polling and returns only essential status information.
    """
    job_service = get_job_service(db)
    job = job_service.get_job_or_404(job_id)

    return JobStatusResponse(
        id=job.id,
        status=job.status.value,
        progress=job.progress,
        error_message=job.error_message
    )


@router.get("/{job_id}/translation", response_model=TranslationDataResponse)
async def get_translation(
    job_id: str,
    db: Session = Depends(get_db)
) -> TranslationDataResponse:
    """
    Get original and translated text for reviewing translation.

    **Path Parameters**:
    - job_id: Unique job identifier

    **Response**:
    - job_id: Job identifier
    - source_language: Source language code
    - target_language: Target language code
    - original_text: Original text from the file
    - translated_text: Translated text
    - file_name: Original file name
    - completed_at: Completion timestamp

    **Requirements**:
    - Job must be in COMPLETED status
    - Translation texts must be available

    **Errors**:
    - 400: Job not completed yet
    - 404: Job not found or translation texts not available
    """
    job_service = get_job_service(db)
    job = job_service.get_job_or_404(job_id)

    # Check if job is completed
    if job.status != JobStatus.COMPLETED:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "JOB_NOT_COMPLETED",
                "message": "Translation not completed yet",
                "details": f"Job status is {job.status.value}, expected completed"
            }
        )

    # Check if translation texts are available
    if not job.original_text or not job.translated_text:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "TRANSLATION_NOT_AVAILABLE",
                "message": "Translation text not available",
                "details": "The translation review data has not been saved or has been deleted"
            }
        )

    logger.info(f"Retrieved translation review data for job: {job_id}")

    # Try to load segment-level data with detected languages
    segments_data = None
    if job.output_path:
        import os
        import json
        output_dir = os.path.dirname(job.output_path)
        segments_file = os.path.join(output_dir, "translation_segments.json")

        if os.path.exists(segments_file):
            try:
                with open(segments_file, 'r', encoding='utf-8') as f:
                    segments_data = json.load(f)
                logger.info(f"Loaded {len(segments_data)} segments with detected languages for job {job_id}")
            except Exception as e:
                logger.warning(f"Failed to load segments file for job {job_id}: {e}")

    return TranslationDataResponse(
        job_id=job.id,
        source_language=job.source_language,
        target_language=job.target_language,
        original_text=job.original_text,
        translated_text=job.translated_text,
        file_name=job.file_name,
        completed_at=job.completed_at,
        segments=segments_data
    )


@router.get("/{job_id}/segments")
async def get_job_segments(
    job_id: str,
    db: Session = Depends(get_db)
):
    """
    Get live translation segments for a job (for real-time feed).

    **Path Parameters**:
    - job_id: Unique job identifier

    **Response**:
    - Array of segment translations in SegmentTranslation format
    - Matches WebSocket broadcast format for consistency

    **Use Case**:
    - Used by LiveTranslationViewer to load existing segments when component mounts
    - Complements real-time WebSocket updates

    **Note**: Returns empty array if segments file doesn't exist yet
    """
    job_service = get_job_service(db)
    job = job_service.get_job_or_404(job_id)

    # Load segments from translation_segments.json if it exists
    # During active translation, output_path may be None, so construct path from job_id
    import os
    import json
    from datetime import datetime

    if job.output_path:
        # For completed jobs, use output_path directory
        output_dir = os.path.dirname(job.output_path)
    else:
        # For active translation, use job_id directory
        output_dir = f"./user-generated-data/processed/{job_id}"

    segments_file = os.path.join(output_dir, "translation_segments.json")

    if os.path.exists(segments_file):
        try:
            with open(segments_file, 'r', encoding='utf-8') as f:
                segments_data = json.load(f)

            # Transform to match SegmentTranslation interface (same as WebSocket broadcast)
            # JSON file has: segment_id, original_text, translated_text, detected_language, language_confidence, status
            # Frontend needs: job_id, segment_id, segment_index, total_segments, original_text, translated_text, detected_language, progress, stage, timestamp
            transformed_segments = []
            total = len(segments_data)

            for index, seg in enumerate(segments_data):
                transformed_segments.append({
                    "job_id": job_id,
                    "segment_id": seg.get("segment_id", f"seg_{index}"),
                    "segment_index": index,
                    "total_segments": total,
                    "original_text": seg.get("original_text", ""),
                    "translated_text": seg.get("translated_text", ""),
                    "detected_language": seg.get("detected_language", "en"),
                    "progress": 100.0,  # Segments in file are already completed
                    "stage": "completed",
                    "timestamp": datetime.utcnow().isoformat() + "Z"
                })

            logger.info(f"Loaded and transformed {len(transformed_segments)} segments for job {job_id}")
            return {"success": True, "segments": transformed_segments}
        except Exception as e:
            logger.warning(f"Failed to load segments file for job {job_id}: {e}")
            return {"success": True, "segments": []}

    return {"success": True, "segments": []}


@router.post("/{job_id}/cancel", response_model=SuccessResponse)
async def cancel_job(
    job_id: str,
    db: Session = Depends(get_db)
) -> SuccessResponse:
    """
    Cancel a running or pending job.

    **Path Parameters**:
    - job_id: Unique job identifier

    **Behavior**:
    - Pending/Processing jobs: Marked as cancelled
    - Completed/Failed jobs: Returns error (cannot cancel)

    **Note**: This does not delete the job, only cancels it.
    """
    from app.workers.tasks import cancel_job as cancel_job_task

    job_service = get_job_service(db)
    job = job_service.get_job_or_404(job_id)

    # Check if job can be cancelled
    if job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "CANNOT_CANCEL",
                "message": f"Cannot cancel job with status: {job.status.value}",
                "details": "Only pending or processing jobs can be cancelled"
            }
        )

    # Mark as cancelled in database
    job_service.update_job_status(job_id, JobStatus.CANCELLED)

    # Trigger async cancellation task to cleanup Celery task
    cancel_job_task.delay(job_id)

    logger.info(f"Cancelled job: {job_id}")

    return SuccessResponse(
        success=True,
        data={"job_id": job_id, "status": "cancelled"},
        message="Job cancelled successfully"
    )


@router.delete("/{job_id}", response_model=SuccessResponse)
async def delete_job(
    job_id: str,
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage_service)
) -> SuccessResponse:
    """
    Cancel and delete a job.

    **Path Parameters**:
    - job_id: Unique job identifier

    **Behavior**:
    - Pending/Processing jobs: Cancelled and deleted
    - Completed/Failed jobs: Deleted with all associated files

    **Note**: This operation cannot be undone.
    """
    job_service = get_job_service(db)

    # Get job to check status
    job = job_service.get_job_or_404(job_id)

    # If job is processing, mark as cancelled first
    if job.status == JobStatus.PROCESSING:
        job_service.update_job_status(
            job_id=job_id,
            status=JobStatus.CANCELLED
        )
        logger.info(f"Cancelled processing job: {job_id}")

    # Delete associated files
    storage.delete_job_files(job_id)
    logger.info(f"Deleted files for job: {job_id}")

    # Delete job record
    job_service.delete_job(job_id)
    logger.info(f"Deleted job: {job_id}")

    return SuccessResponse(
        success=True,
        data={"job_id": job_id},
        message="Job deleted successfully"
    )


@router.get("/stats/summary", tags=["jobs"])
async def get_stats(
    db: Session = Depends(get_db)
) -> dict:
    """
    Get job statistics summary.

    **Response**:
    - total: Total number of jobs
    - by_status: Count of jobs by status
    """
    job_service = get_job_service(db)
    return job_service.get_job_stats()


@router.patch("/{job_id}/segments/{segment_id}", response_model=SegmentUpdateResponse)
async def update_segment(
    job_id: str,
    segment_id: str,
    request: SegmentUpdateRequest,
    db: Session = Depends(get_db)
) -> SegmentUpdateResponse:
    """
    Update a segment's detected language and re-translate it.

    **Path Parameters**:
    - job_id: Unique job identifier
    - segment_id: Segment identifier (e.g., 'seg_abc123_0_5')

    **Request Body**:
    - detected_language: New detected source language code (e.g., 'es', 'fr')
    - force_retranslate: Force re-translation with new language (default: true)

    **Response**:
    - Updated segment with new translation

    **Behavior**:
    - Loads segment from translation_segments.json
    - Updates the detected_source_language field
    - Re-translates using HunyuanTranslator with new source language
    - Saves updated segment back to JSON
    - Increments job's modified_segments_count

    **Requirements**:
    - Job must be completed
    - translation_segments.json must exist
    - Segment must exist in the file

    **Example**:
    ```
    PATCH /api/v1/jobs/abc-123/segments/seg_abc123_0_5
    {
      "detected_language": "es",
      "force_retranslate": true
    }
    ```
    """
    job_service = get_job_service(db)

    try:
        # Update segment and re-translate
        updated_segment = job_service.update_segment_translation(
            job_id=job_id,
            segment_id=segment_id,
            new_detected_language=request.detected_language
        )

        logger.info(
            f"Updated segment {segment_id} for job {job_id}: "
            f"new language={request.detected_language}"
        )

        return SegmentUpdateResponse(
            success=True,
            segment_id=updated_segment['segment_id'],
            original_text=updated_segment['original_text'],
            translated_text=updated_segment['translated_text'],
            detected_language=updated_segment['detected_language'],
            language_confidence=updated_segment.get('language_confidence', 1.0),
            status=updated_segment.get('status', 'translated'),
            message="Segment updated and re-translated successfully"
        )

    except Exception as e:
        logger.error(f"Error updating segment {segment_id} for job {job_id}: {str(e)}")
        raise


@router.post("/{job_id}/regenerate", response_model=FileRegenerateResponse)
async def regenerate_file(
    job_id: str,
    db: Session = Depends(get_db)
) -> FileRegenerateResponse:
    """
    Regenerate complete file from updated segments, creating a new version.

    **Path Parameters**:
    - job_id: Unique job identifier

    **Response**:
    - version: New version number
    - file_path: Path to regenerated file
    - file_name: Name of regenerated file
    - download_url: URL to download the new version
    - modified_segments_count: Number of segments modified since last version

    **Behavior**:
    - Loads all segments from translation_segments.json
    - Runs reconstructor with updated segments (same logic as original)
    - Creates NEW version of the file (doesn't overwrite existing)
    - Saves as: {original_name}_translated_{target_lang}_v{version}.{ext}
    - Updates job model with new version info
    - Resets modified_segments_count to 0

    **Versioning**:
    - Version 1 is the original translation
    - Each regeneration creates a new version (v2, v3, etc.)
    - All versions are kept and can be downloaded
    - Versions are stored in job.versions JSON array

    **Requirements**:
    - Job must be completed
    - translation_segments.json must exist
    - extraction_manifest.json must exist (for reconstruction)

    **Example**:
    ```
    POST /api/v1/jobs/abc-123/regenerate
    ```

    Response:
    ```json
    {
      "success": true,
      "job_id": "abc-123",
      "version": 2,
      "file_path": "/path/to/document_translated_es_v2.docx",
      "file_name": "document_translated_es_v2.docx",
      "download_url": "/api/v1/jobs/abc-123/download?version=2",
      "modified_segments_count": 3,
      "message": "File regenerated successfully with 3 modified segments"
    }
    ```
    """
    job_service = get_job_service(db)

    try:
        # Regenerate file from segments
        result = job_service.regenerate_file_from_segments(job_id)

        logger.info(
            f"Regenerated file for job {job_id}: "
            f"version={result['version']}, file={result['file_name']}"
        )

        return FileRegenerateResponse(
            success=True,
            job_id=job_id,
            version=result['version'],
            file_path=result['file_path'],
            file_name=result['file_name'],
            download_url=result['download_url'],
            modified_segments_count=result['modified_segments_count'],
            message=f"File regenerated successfully with {result['modified_segments_count']} modified segments"
        )

    except Exception as e:
        logger.error(f"Error regenerating file for job {job_id}: {str(e)}")
        raise
