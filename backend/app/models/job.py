"""
Database models for translation jobs.
"""

import uuid
import json
from datetime import datetime
from typing import Optional, List, Dict
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.declarative import declarative_base
import enum


Base = declarative_base()


class JobStatus(str, enum.Enum):
    """Job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobType(str, enum.Enum):
    """Supported file types."""
    PPTX = "pptx"
    PDF = "pdf"
    DOCX = "docx"


class Job(Base):
    """Translation job database model."""

    __tablename__ = "jobs"

    # Primary key
    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
        nullable=False
    )

    # File information
    file_name = Column(String(255), nullable=False)
    file_type = Column(SQLEnum(JobType), nullable=False)
    file_size = Column(Integer, nullable=False)  # Size in bytes

    # Language settings
    source_language = Column(String(10), nullable=True)  # Nullable for auto-detection
    target_language = Column(String(10), nullable=False)

    # Job status
    status = Column(
        SQLEnum(JobStatus),
        default=JobStatus.PENDING,
        nullable=False
    )
    progress = Column(Float, default=0.0, nullable=False)  # 0-100

    # File paths
    input_path = Column(String(512), nullable=True)
    output_path = Column(String(512), nullable=True)

    # Translation content (for review feature)
    original_text = Column(Text, nullable=True)
    translated_text = Column(Text, nullable=True)

    # Error tracking
    error_message = Column(String(1024), nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)

    # Metadata
    estimated_duration = Column(Integer, nullable=True)  # Seconds
    actual_duration = Column(Integer, nullable=True)  # Seconds

    # Versioning (for file regeneration)
    versions = Column(Text, nullable=True)  # JSON array of version info
    current_version = Column(Integer, default=1, nullable=False)
    modified_segments_count = Column(Integer, default=0, nullable=False)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)

    def __repr__(self) -> str:
        """String representation of Job."""
        return (
            f"<Job(id={self.id}, file_name={self.file_name}, "
            f"status={self.status}, progress={self.progress}%)>"
        )

    def to_dict(self) -> dict:
        """Convert job to dictionary."""
        # Parse versions JSON if present
        versions_list = None
        if self.versions:
            try:
                versions_list = json.loads(self.versions)
            except (json.JSONDecodeError, TypeError):
                versions_list = None

        return {
            "id": self.id,
            "file_name": self.file_name,
            "file_type": self.file_type.value if self.file_type else None,
            "file_size": self.file_size,
            "source_language": self.source_language,
            "target_language": self.target_language,
            "status": self.status.value if self.status else None,
            "progress": self.progress,
            "input_path": self.input_path,
            "output_path": self.output_path,
            "original_text": self.original_text,
            "translated_text": self.translated_text,
            "error_message": self.error_message,
            "retry_count": self.retry_count,
            "estimated_duration": self.estimated_duration,
            "actual_duration": self.actual_duration,
            "versions": versions_list,
            "current_version": self.current_version,
            "modified_segments_count": self.modified_segments_count,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    def get_versions(self) -> List[Dict]:
        """
        Get versions list from JSON column.

        Returns:
            List of version dictionaries
        """
        if not self.versions:
            return []
        try:
            return json.loads(self.versions)
        except (json.JSONDecodeError, TypeError):
            return []

    def set_versions(self, versions_list: List[Dict]) -> None:
        """
        Set versions list in JSON column.

        Args:
            versions_list: List of version dictionaries
        """
        self.versions = json.dumps(versions_list)

    @property
    def is_expired(self) -> bool:
        """Check if job files have expired."""
        from app.config import settings
        if not self.completed_at:
            return False

        expiry_time = self.completed_at.timestamp() + (
            settings.file_expiry_hours * 3600
        )
        return datetime.utcnow().timestamp() > expiry_time

    @property
    def is_terminal_state(self) -> bool:
        """Check if job is in a terminal state."""
        return self.status in [
            JobStatus.COMPLETED,
            JobStatus.FAILED,
            JobStatus.CANCELLED
        ]
