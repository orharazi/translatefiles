"""
Job management service for translation jobs.
"""

import uuid
from typing import Optional, List, Tuple, Dict
from datetime import datetime
from sqlalchemy import create_engine, desc, func
from sqlalchemy.orm import sessionmaker, Session
from fastapi import HTTPException
from app.models.job import Base, Job, JobStatus, JobType
from app.config import settings
from app.utils.logger import get_logger


logger = get_logger()


# Database setup
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if "sqlite" in settings.database_url else {}
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db() -> None:
    """Initialize database tables."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database initialized")


def get_db() -> Session:
    """Get database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class JobService:
    """Service for managing translation jobs."""

    def __init__(self, db: Session):
        """
        Initialize job service.

        Args:
            db: Database session
        """
        self.db = db

    def create_job(
        self,
        file_name: str,
        file_type: JobType,
        file_size: int,
        source_language: str,
        target_language: str,
        input_path: str
    ) -> Job:
        """
        Create a new translation job.

        Args:
            file_name: Name of the uploaded file
            file_type: Type of the file
            file_size: Size of the file in bytes
            source_language: Source language code
            target_language: Target language code
            input_path: Path to uploaded file

        Returns:
            Created Job instance
        """
        try:
            job = Job(
                id=str(uuid.uuid4()),
                file_name=file_name,
                file_type=file_type,
                file_size=file_size,
                source_language=source_language,
                target_language=target_language,
                status=JobStatus.PENDING,
                progress=0.0,
                input_path=input_path,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )

            self.db.add(job)
            self.db.commit()
            self.db.refresh(job)

            logger.info(f"Created job {job.id} for file {file_name}")
            return job

        except Exception as e:
            self.db.rollback()
            logger.error(f"Error creating job: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "DATABASE_ERROR",
                    "message": "Failed to create job",
                    "details": str(e)
                }
            )

    def get_job(self, job_id: str) -> Optional[Job]:
        """
        Get job by ID.

        Args:
            job_id: Job identifier

        Returns:
            Job instance or None
        """
        try:
            return self.db.query(Job).filter(Job.id == job_id).first()
        except Exception as e:
            logger.error(f"Error fetching job {job_id}: {str(e)}")
            return None

    def get_job_or_404(self, job_id: str) -> Job:
        """
        Get job by ID or raise 404.

        Args:
            job_id: Job identifier

        Returns:
            Job instance

        Raises:
            HTTPException: If job not found
        """
        job = self.get_job(job_id)
        if not job:
            raise HTTPException(
                status_code=404,
                detail={
                    "code": "JOB_NOT_FOUND",
                    "message": f"Job {job_id} not found",
                    "details": "The requested job does not exist"
                }
            )
        return job

    def update_job_status(
        self,
        job_id: str,
        status: JobStatus,
        progress: Optional[float] = None,
        error_message: Optional[str] = None
    ) -> Job:
        """
        Update job status and progress.

        Args:
            job_id: Job identifier
            status: New status
            progress: New progress value (0-100)
            error_message: Optional error message

        Returns:
            Updated Job instance
        """
        try:
            job = self.get_job_or_404(job_id)

            job.status = status
            job.updated_at = datetime.utcnow()

            if progress is not None:
                job.progress = max(0.0, min(100.0, progress))

            if error_message:
                job.error_message = error_message

            # Set timestamps based on status
            if status == JobStatus.PROCESSING and not job.started_at:
                job.started_at = datetime.utcnow()

            if status in [JobStatus.COMPLETED, JobStatus.FAILED]:
                job.completed_at = datetime.utcnow()
                if job.started_at:
                    duration = (job.completed_at - job.started_at).total_seconds()
                    job.actual_duration = int(duration)

            self.db.commit()
            self.db.refresh(job)

            logger.info(
                f"Updated job {job_id}: status={status.value}, "
                f"progress={job.progress}%"
            )
            return job

        except HTTPException:
            raise
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error updating job {job_id}: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "DATABASE_ERROR",
                    "message": "Failed to update job",
                    "details": str(e)
                }
            )

    def set_output_path(self, job_id: str, output_path: str) -> Job:
        """
        Set output path for completed job.

        Args:
            job_id: Job identifier
            output_path: Path to processed file

        Returns:
            Updated Job instance
        """
        try:
            job = self.get_job_or_404(job_id)
            job.output_path = output_path
            job.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(job)

            logger.info(f"Set output path for job {job_id}: {output_path}")
            return job

        except HTTPException:
            raise
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error setting output path for job {job_id}: {str(e)}")
            raise

    def save_translation_texts(
        self,
        job_id: str,
        original_text: str,
        translated_text: str
    ) -> Job:
        """
        Save original and translated text for translation review feature.

        Args:
            job_id: Job identifier
            original_text: Original text extracted from the file
            translated_text: Translated text

        Returns:
            Updated Job instance
        """
        try:
            job = self.get_job_or_404(job_id)
            job.original_text = original_text
            job.translated_text = translated_text
            job.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(job)

            logger.info(
                f"Saved translation texts for job {job_id}: "
                f"original={len(original_text)} chars, "
                f"translated={len(translated_text)} chars"
            )
            return job

        except HTTPException:
            raise
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error saving translation texts for job {job_id}: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "DATABASE_ERROR",
                    "message": "Failed to save translation texts",
                    "details": str(e)
                }
            )

    def get_all_jobs(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[JobStatus] = None
    ) -> Tuple[List[Job], int]:
        """
        Get paginated list of jobs.

        Args:
            page: Page number (1-indexed)
            page_size: Number of jobs per page
            status: Optional status filter

        Returns:
            Tuple of (jobs list, total count)
        """
        try:
            query = self.db.query(Job)

            # Apply status filter if provided
            if status:
                query = query.filter(Job.status == status)

            # Get total count
            total = query.count()

            # Apply pagination
            offset = (page - 1) * page_size
            jobs = query.order_by(desc(Job.created_at)).offset(offset).limit(page_size).all()

            return jobs, total

        except Exception as e:
            logger.error(f"Error fetching jobs: {str(e)}")
            return [], 0

    def delete_job(self, job_id: str) -> bool:
        """
        Delete a job.

        Args:
            job_id: Job identifier

        Returns:
            True if deleted, False if not found
        """
        try:
            job = self.get_job(job_id)
            if not job:
                return False

            self.db.delete(job)
            self.db.commit()

            logger.info(f"Deleted job {job_id}")
            return True

        except Exception as e:
            self.db.rollback()
            logger.error(f"Error deleting job {job_id}: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "DATABASE_ERROR",
                    "message": "Failed to delete job",
                    "details": str(e)
                }
            )

    def increment_retry_count(self, job_id: str) -> Job:
        """
        Increment retry count for a job.

        Args:
            job_id: Job identifier

        Returns:
            Updated Job instance
        """
        try:
            job = self.get_job_or_404(job_id)
            job.retry_count += 1
            job.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(job)

            logger.info(f"Incremented retry count for job {job_id}: {job.retry_count}")
            return job

        except HTTPException:
            raise
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error incrementing retry count for job {job_id}: {str(e)}")
            raise

    def get_job_stats(self) -> dict:
        """
        Get job statistics.

        Returns:
            Dictionary with job statistics
        """
        try:
            total = self.db.query(func.count(Job.id)).scalar()

            stats = {
                "total": total,
                "by_status": {}
            }

            # Count by status
            for status in JobStatus:
                count = self.db.query(func.count(Job.id)).filter(
                    Job.status == status
                ).scalar()
                stats["by_status"][status.value] = count

            return stats

        except Exception as e:
            logger.error(f"Error fetching job stats: {str(e)}")
            return {"total": 0, "by_status": {}}

    def update_segment_translation(
        self,
        job_id: str,
        segment_id: str,
        new_detected_language: str
    ) -> dict:
        """
        Update a segment's detected language and re-translate it.

        Args:
            job_id: Job identifier
            segment_id: Segment identifier
            new_detected_language: New detected source language code

        Returns:
            Updated segment data dictionary

        Raises:
            HTTPException: If job/segment not found or translation fails
        """
        import os
        import json
        import asyncio
        from app.core.translators.hunyuan_translator import HunyuanTranslator, TranslationConfig
        from app.config import settings

        try:
            # Get job
            job = self.get_job_or_404(job_id)

            # Load segments file
            if not job.output_path:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "JOB_NOT_COMPLETED",
                        "message": "Job has no output path",
                        "details": "Translation must be completed before updating segments"
                    }
                )

            output_dir = os.path.dirname(job.output_path)
            segments_file = os.path.join(output_dir, "translation_segments.json")

            if not os.path.exists(segments_file):
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "SEGMENTS_NOT_FOUND",
                        "message": "Translation segments file not found",
                        "details": f"Expected file at {segments_file}"
                    }
                )

            # Load segments
            with open(segments_file, 'r', encoding='utf-8') as f:
                segments = json.load(f)

            # Find the segment
            segment = None
            segment_index = None
            for i, seg in enumerate(segments):
                if seg['segment_id'] == segment_id:
                    segment = seg
                    segment_index = i
                    break

            if not segment:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "SEGMENT_NOT_FOUND",
                        "message": f"Segment {segment_id} not found",
                        "details": f"Available segments: {len(segments)}"
                    }
                )

            # Update detected language
            old_language = segment.get('detected_language')
            segment['detected_language'] = new_detected_language

            # Re-translate the segment with new source language
            logger.info(
                f"Re-translating segment {segment_id} from {new_detected_language} "
                f"to {job.target_language} (was: {old_language})"
            )

            # Initialize Hunyuan translator
            translator = HunyuanTranslator(
                model_name=settings.hunyuan_model,
                api_token=settings.hunyuan_token if settings.hunyuan_token else None,
                endpoint_url=settings.hunyuan_endpoint_url
            )

            # Translate
            config = TranslationConfig(
                source_language=new_detected_language,
                target_language=job.target_language,
                preserve_formatting=True
            )

            # Run async translation
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(
                    translator.translate(segment['original_text'], config)
                )
            finally:
                loop.close()

            # Update segment with new translation
            segment['translated_text'] = result['translated_text']
            segment['language_confidence'] = 1.0  # Manual override has full confidence
            segment['status'] = 'manually_updated'

            # Update segments array
            segments[segment_index] = segment

            # Save updated segments
            with open(segments_file, 'w', encoding='utf-8') as f:
                json.dump(segments, f, ensure_ascii=False, indent=2)

            # Increment modified segments count
            self.increment_modified_segments(job_id)

            logger.info(
                f"Updated segment {segment_id}: {old_language} -> {new_detected_language}, "
                f"new translation: {result['translated_text'][:50]}..."
            )

            return segment

        except HTTPException:
            raise
        except Exception as e:
            logger.error(f"Error updating segment {segment_id} for job {job_id}: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "SEGMENT_UPDATE_ERROR",
                    "message": "Failed to update segment",
                    "details": str(e)
                }
            )

    def regenerate_file_from_segments(self, job_id: str) -> dict:
        """
        Regenerate translated file from updated segments, creating a new version.

        Args:
            job_id: Job identifier

        Returns:
            Dictionary with new version info

        Raises:
            HTTPException: If regeneration fails
        """
        import os
        import json
        from datetime import datetime
        from app.core.reconstructors.segment_pptx_reconstructor import SegmentPPTXReconstructor
        from app.core.reconstructors.segment_pdf_reconstructor import SegmentPDFReconstructor
        from app.core.reconstructors.segment_docx_reconstructor import SegmentDOCXReconstructor
        from app.models.segment import ReconstructionPlan, TranslatedSegment, TranslationStatus
        from app.models.job import JobType

        try:
            # Get job
            job = self.get_job_or_404(job_id)

            # Load segments file
            if not job.output_path:
                raise HTTPException(
                    status_code=400,
                    detail={
                        "code": "JOB_NOT_COMPLETED",
                        "message": "Job has no output path",
                        "details": "Translation must be completed before regenerating"
                    }
                )

            output_dir = os.path.dirname(job.output_path)
            segments_file = os.path.join(output_dir, "translation_segments.json")

            if not os.path.exists(segments_file):
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "SEGMENTS_NOT_FOUND",
                        "message": "Translation segments file not found",
                        "details": f"Expected file at {segments_file}"
                    }
                )

            # Load segments and manifest
            with open(segments_file, 'r', encoding='utf-8') as f:
                segments_data = json.load(f)

            # Load original manifest (should be saved with segments)
            manifest_file = os.path.join(output_dir, "extraction_manifest.json")
            if not os.path.exists(manifest_file):
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "MANIFEST_NOT_FOUND",
                        "message": "Extraction manifest not found",
                        "details": "Cannot regenerate without original document structure"
                    }
                )

            # For now, we'll reconstruct using the updated segments
            # This is a simplified approach - in production you'd want to load the full manifest
            logger.info(f"Regenerating file for job {job_id} with {len(segments_data)} segments")

            # Increment version
            new_version = job.current_version + 1

            # Generate new output filename with version
            base_name = os.path.splitext(job.file_name)[0]
            extension = os.path.splitext(job.file_name)[1]
            new_file_name = f"{base_name}_translated_{job.target_language}_v{new_version}{extension}"
            new_output_path = os.path.join(output_dir, new_file_name)

            # For this simplified implementation, we'll use a helper to reconstruct
            # In production, you'd load the full manifest and call the appropriate reconstructor
            self._reconstruct_from_segments(
                job=job,
                segments_data=segments_data,
                output_path=new_output_path
            )

            # Add version to versions list
            versions = job.get_versions()
            version_info = {
                "version": new_version,
                "file_path": new_output_path,
                "file_name": new_file_name,
                "created_at": datetime.utcnow().isoformat(),
                "modified_segments_count": job.modified_segments_count
            }
            versions.append(version_info)
            job.set_versions(versions)

            # Update job
            job.current_version = new_version
            job.output_path = new_output_path  # Update to latest version
            job.modified_segments_count = 0  # Reset counter
            job.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(job)

            logger.info(f"Regenerated file for job {job_id}: version {new_version}, path: {new_output_path}")

            return {
                "version": new_version,
                "file_path": new_output_path,
                "file_name": new_file_name,
                "download_url": f"/api/v1/jobs/{job_id}/download?version={new_version}",
                "modified_segments_count": version_info["modified_segments_count"]
            }

        except HTTPException:
            raise
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error regenerating file for job {job_id}: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "REGENERATION_ERROR",
                    "message": "Failed to regenerate file",
                    "details": str(e)
                }
            )

    def _reconstruct_from_segments(self, job: Job, segments_data: list, output_path: str) -> None:
        """
        Helper to reconstruct file from segments.
        Simplified version - uses segment text to rebuild document.

        Args:
            job: Job instance
            segments_data: List of segment dictionaries
            output_path: Path for new output file
        """
        from app.models.job import JobType

        # Extract translated texts
        translated_texts = [seg['translated_text'] for seg in segments_data]

        # Use appropriate reconstructor based on file type
        if job.file_type == JobType.PPTX:
            from app.core.reconstructors.pptx_reconstructor import PPTXReconstructor
            reconstructor = PPTXReconstructor()
            # Load original presentation for structure
            from pptx import Presentation
            original_prs = Presentation(job.input_path)
            metadata = {"presentation": original_prs}
            reconstructor.reconstruct(
                translated_content=translated_texts,
                original_metadata=metadata,
                output_path=output_path
            )
        elif job.file_type == JobType.PDF:
            from app.core.reconstructors.pdf_reconstructor import PDFReconstructor
            reconstructor = PDFReconstructor()
            reconstructor.reconstruct(
                translated_text=translated_texts,
                structure_info={},
                output_path=output_path,
                metadata={},
                target_language=job.target_language
            )
        elif job.file_type == JobType.DOCX:
            from app.core.reconstructors.docx_reconstructor import DOCXReconstructor
            reconstructor = DOCXReconstructor()
            reconstructor.reconstruct(
                translated_text=translated_texts,
                structure_info={},
                output_path=output_path,
                metadata={}
            )

        logger.info(f"Reconstructed {job.file_type.value} file: {output_path}")

    def increment_modified_segments(self, job_id: str) -> Job:
        """
        Increment the count of modified segments.

        Args:
            job_id: Job identifier

        Returns:
            Updated Job instance
        """
        try:
            job = self.get_job_or_404(job_id)
            job.modified_segments_count += 1
            job.updated_at = datetime.utcnow()

            self.db.commit()
            self.db.refresh(job)

            logger.info(f"Incremented modified segments count for job {job_id}: {job.modified_segments_count}")
            return job

        except HTTPException:
            raise
        except Exception as e:
            self.db.rollback()
            logger.error(f"Error incrementing modified segments for job {job_id}: {str(e)}")
            raise

    def get_job_versions(self, job_id: str) -> List[dict]:
        """
        Get all versions for a job.

        Args:
            job_id: Job identifier

        Returns:
            List of version dictionaries
        """
        job = self.get_job_or_404(job_id)
        return job.get_versions()


def get_job_service(db: Session) -> JobService:
    """
    Get job service instance.

    Args:
        db: Database session

    Returns:
        JobService instance
    """
    return JobService(db)
