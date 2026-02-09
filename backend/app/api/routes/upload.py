"""
File upload endpoint for creating translation jobs.
"""

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.schemas import SuccessResponse, JobCreate
from app.services.job_service import get_db, get_job_service, JobService
from app.services.storage_service import get_storage_service, StorageService
from app.utils.file_validator import validate_upload_file
from app.utils.logger import get_logger


logger = get_logger()
router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=SuccessResponse)
async def upload_file(
    file: UploadFile = File(..., description="File to translate"),
    source_language: str = Form(None, description="Source language code (e.g., 'en'). Optional - auto-detected if not provided."),
    target_language: str = Form(..., description="Target language code (e.g., 'es')"),
    db: Session = Depends(get_db),
    storage: StorageService = Depends(get_storage_service)
) -> SuccessResponse:
    """
    Upload a file for translation.

    Creates a new translation job and stores the uploaded file.

    **Request**:
    - multipart/form-data with file and language parameters
    - source_language is optional and will be auto-detected per segment if not provided

    **Response**:
    - job_id: Unique identifier for tracking the job
    - status: Initial job status (pending)
    - estimated_time: Estimated processing time in seconds

    **Supported file types**:
    - PowerPoint: .pptx
    - PDF: .pdf
    - Word: .docx
    - Audio: .mp3, .wav, .m4a, .flac, .ogg

    **File size limits**:
    - Documents: 100MB
    - Audio files: 500MB
    """
    # Validate language codes (only if source_language is provided)
    if source_language and source_language == target_language:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "INVALID_LANGUAGES",
                "message": "Source and target languages must be different",
                "details": f"Both are set to '{source_language}'"
            }
        )

    # Validate file
    file_type, file_size = await validate_upload_file(file)

    logger.info(
        f"Processing upload: {file.filename} "
        f"({'auto-detect' if not source_language else source_language} -> {target_language})"
    )

    try:
        # Create job service
        job_service = get_job_service(db)

        # Create job record first (to get job_id)
        job = job_service.create_job(
            file_name=file.filename,
            file_type=file_type,
            file_size=file_size,
            source_language=source_language.lower() if source_language else None,
            target_language=target_language.lower(),
            input_path=""  # Will be updated after saving
        )

        # Save uploaded file
        input_path = await storage.save_upload_file(file, job.id)

        # Update job with input path
        job.input_path = input_path
        db.commit()

        # Estimate processing time based on file size and type
        # Rough estimates: 1MB = 30 seconds for documents, 1MB = 60 seconds for audio
        size_mb = file_size / (1024 * 1024)
        if file_type.value == "audio":
            estimated_time = int(size_mb * 60)
        else:
            estimated_time = int(size_mb * 30)

        estimated_time = max(60, estimated_time)  # Minimum 1 minute

        # Trigger Celery task
        from app.workers.tasks import process_translation_job
        process_translation_job.delay(job.id)

        logger.info(
            f"Job created successfully: {job.id} "
            f"(estimated time: {estimated_time}s) - Task queued"
        )

        return SuccessResponse(
            success=True,
            data={
                "job_id": job.id,
                "status": job.status.value,
                "estimated_time": estimated_time
            },
            message="Job created successfully"
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error processing upload: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail={
                "code": "UPLOAD_ERROR",
                "message": "Failed to process upload",
                "details": str(e)
            }
        )
