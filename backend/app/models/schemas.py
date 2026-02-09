"""
Pydantic schemas for request/response validation.
"""

from datetime import datetime
from typing import Optional, List
import json
from pydantic import BaseModel, Field, validator
from app.models.job import JobStatus, JobType


class JobCreate(BaseModel):
    """Schema for creating a new translation job."""

    source_language: Optional[str] = Field(
        None,
        min_length=2,
        max_length=10,
        description="Source language code (e.g., 'en', 'es'). Optional - auto-detected if not provided."
    )
    target_language: str = Field(
        ...,
        min_length=2,
        max_length=10,
        description="Target language code (e.g., 'en', 'es')"
    )

    @validator("source_language", "target_language")
    def validate_language_code(cls, v: Optional[str]) -> Optional[str]:
        """Validate language code format."""
        if v is None:
            return None
        if not v.isalpha():
            raise ValueError("Language code must contain only letters")
        return v.lower()

    class Config:
        schema_extra = {
            "example": {
                "source_language": None,
                "target_language": "es"
            }
        }


class JobResponse(BaseModel):
    """Schema for job response."""

    id: str
    file_name: str
    file_type: str
    file_size: int
    source_language: Optional[str] = None
    target_language: str
    status: str
    progress: float = Field(ge=0, le=100)
    error_message: Optional[str] = None
    estimated_duration: Optional[int] = None
    actual_duration: Optional[int] = None
    versions: Optional[List[dict]] = None
    current_version: int = 1
    modified_segments_count: int = 0
    created_at: datetime
    updated_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    @validator('versions', pre=True)
    def parse_versions_json(cls, v):
        """Parse versions from JSON string to list."""
        if v is None:
            return None
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, TypeError):
                return None
        return v

    class Config:
        from_attributes = True
        schema_extra = {
            "example": {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "file_name": "presentation.pptx",
                "file_type": "pptx",
                "file_size": 2048576,
                "source_language": None,
                "target_language": "es",
                "status": "processing",
                "progress": 45.5,
                "error_message": None,
                "estimated_duration": 300,
                "actual_duration": None,
                "versions": [],
                "current_version": 1,
                "modified_segments_count": 0,
                "created_at": "2024-11-25T10:30:00",
                "updated_at": "2024-11-25T10:32:30",
                "started_at": "2024-11-25T10:30:05",
                "completed_at": None
            }
        }


class JobStatusResponse(BaseModel):
    """Schema for job status response."""

    id: str
    status: str
    progress: float = Field(ge=0, le=100)
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class TranslationSegmentData(BaseModel):
    """Schema for a single translated segment with detected language."""

    segment_id: str
    original_text: str
    translated_text: str
    detected_language: Optional[str] = None
    language_confidence: float = 0.0
    status: str = "translated"

    class Config:
        schema_extra = {
            "example": {
                "segment_id": "seg_abc123_0_5",
                "original_text": "Hello world",
                "translated_text": "Hola mundo",
                "detected_language": "en",
                "language_confidence": 0.99,
                "status": "translated"
            }
        }


class TranslationDataResponse(BaseModel):
    """Schema for translation review data."""

    job_id: str
    source_language: Optional[str] = None
    target_language: str
    original_text: str
    translated_text: str
    file_name: str
    completed_at: datetime
    segments: Optional[List['TranslationSegmentData']] = None

    class Config:
        from_attributes = True
        schema_extra = {
            "example": {
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "source_language": None,
                "target_language": "es",
                "original_text": "Hello world. This is a test document...",
                "translated_text": "Hola mundo. Este es un documento de prueba...",
                "file_name": "document.docx",
                "completed_at": "2024-11-25T10:35:00",
                "segments": [
                    {
                        "segment_id": "seg_abc123_0_0",
                        "original_text": "Hello world",
                        "translated_text": "Hola mundo",
                        "detected_language": "en",
                        "language_confidence": 0.99,
                        "status": "translated"
                    }
                ]
            }
        }


class JobListResponse(BaseModel):
    """Schema for paginated job list."""

    jobs: List[JobResponse]
    total: int
    page: int
    page_size: int
    total_pages: int

    class Config:
        schema_extra = {
            "example": {
                "jobs": [],
                "total": 42,
                "page": 1,
                "page_size": 20,
                "total_pages": 3
            }
        }


class ErrorDetail(BaseModel):
    """Schema for error details."""

    code: str
    message: str
    details: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "code": "INVALID_FILE_TYPE",
                "message": "File type not supported",
                "details": "Only PPTX, PDF, DOCX, and audio files are allowed"
            }
        }


class ErrorResponse(BaseModel):
    """Schema for error response."""

    success: bool = False
    error: ErrorDetail

    class Config:
        schema_extra = {
            "example": {
                "success": False,
                "error": {
                    "code": "INVALID_FILE_TYPE",
                    "message": "File type not supported",
                    "details": "Only PPTX, PDF, DOCX, and audio files are allowed"
                }
            }
        }


class SuccessResponse(BaseModel):
    """Schema for success response."""

    success: bool = True
    data: dict
    message: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "data": {
                    "job_id": "123e4567-e89b-12d3-a456-426614174000",
                    "status": "pending",
                    "estimated_time": 300
                },
                "message": "Job created successfully"
            }
        }


class HealthResponse(BaseModel):
    """Schema for health check response."""

    status: str
    timestamp: datetime
    version: str = "1.0.0"
    services: dict

    class Config:
        schema_extra = {
            "example": {
                "status": "healthy",
                "timestamp": "2024-11-25T10:30:00",
                "version": "1.0.0",
                "services": {
                    "database": "connected",
                    "redis": "connected",
                    "storage": "available"
                }
            }
        }


class SegmentUpdateRequest(BaseModel):
    """Schema for updating a segment's language and re-translating."""

    detected_language: str = Field(
        ...,
        min_length=2,
        max_length=10,
        description="New detected source language code (e.g., 'en', 'es')"
    )
    force_retranslate: bool = Field(
        True,
        description="Force re-translation of the segment with the new language"
    )

    class Config:
        schema_extra = {
            "example": {
                "detected_language": "es",
                "force_retranslate": True
            }
        }


class SegmentUpdateResponse(BaseModel):
    """Schema for segment update response."""

    success: bool = True
    segment_id: str
    original_text: str
    translated_text: str
    detected_language: str
    language_confidence: float
    status: str
    message: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "segment_id": "seg_abc123_0_5",
                "original_text": "Hello world",
                "translated_text": "Hola mundo",
                "detected_language": "en",
                "language_confidence": 1.0,
                "status": "translated",
                "message": "Segment updated and re-translated successfully"
            }
        }


class FileVersionInfo(BaseModel):
    """Schema for file version information."""

    version: int
    file_path: str
    file_name: str
    created_at: datetime
    modified_segments_count: int

    class Config:
        schema_extra = {
            "example": {
                "version": 1,
                "file_path": "/path/to/document_translated_es.docx",
                "file_name": "document_translated_es.docx",
                "created_at": "2024-12-23T10:35:00",
                "modified_segments_count": 0
            }
        }


class FileRegenerateResponse(BaseModel):
    """Schema for file regeneration response."""

    success: bool = True
    job_id: str
    version: int
    file_path: str
    file_name: str
    download_url: str
    modified_segments_count: int
    message: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "success": True,
                "job_id": "123e4567-e89b-12d3-a456-426614174000",
                "version": 2,
                "file_path": "/path/to/document_translated_es_v2.docx",
                "file_name": "document_translated_es_v2.docx",
                "download_url": "/api/v1/jobs/123e4567-e89b-12d3-a456-426614174000/download?version=2",
                "modified_segments_count": 3,
                "message": "File regenerated successfully with 3 modified segments"
            }
        }
