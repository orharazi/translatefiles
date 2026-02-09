"""
File storage service for managing uploaded and processed files.
"""

import os
import shutil
from pathlib import Path
from typing import Optional
from datetime import datetime
from fastapi import UploadFile, HTTPException
from app.config import settings
from app.utils.logger import get_logger
from app.utils.file_validator import sanitize_filename


logger = get_logger()


class StorageService:
    """Service for file storage operations."""

    def __init__(self):
        """Initialize storage service."""
        self.upload_dir = Path(settings.upload_dir)
        self.processed_dir = Path(settings.processed_dir)
        self.temp_dir = Path(settings.temp_dir)

        # Ensure directories exist
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.processed_dir.mkdir(parents=True, exist_ok=True)
        self.temp_dir.mkdir(parents=True, exist_ok=True)

    async def save_upload_file(
        self,
        file: UploadFile,
        job_id: str
    ) -> str:
        """
        Save an uploaded file.

        Args:
            file: FastAPI UploadFile object
            job_id: Unique job identifier

        Returns:
            Absolute path to saved file

        Raises:
            HTTPException: If save operation fails
        """
        try:
            # Sanitize filename
            safe_filename = sanitize_filename(file.filename)

            # Create job-specific subdirectory
            job_dir = self.upload_dir / job_id
            job_dir.mkdir(parents=True, exist_ok=True)

            # Build file path
            file_path = job_dir / safe_filename

            # Save file
            logger.info(f"Saving upload file to {file_path}")
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            logger.info(f"File saved successfully: {file_path}")
            return str(file_path.absolute())

        except Exception as e:
            logger.error(f"Error saving upload file: {str(e)}")
            raise HTTPException(
                status_code=500,
                detail={
                    "code": "STORAGE_ERROR",
                    "message": "Failed to save uploaded file",
                    "details": str(e)
                }
            )

    def get_upload_path(self, job_id: str, filename: str) -> Path:
        """
        Get path to uploaded file.

        Args:
            job_id: Job identifier
            filename: Name of the file

        Returns:
            Path to the file
        """
        safe_filename = sanitize_filename(filename)
        return self.upload_dir / job_id / safe_filename

    def get_processed_path(self, job_id: str, filename: str) -> Path:
        """
        Get path for processed file.

        Args:
            job_id: Job identifier
            filename: Name of the output file

        Returns:
            Path for the processed file
        """
        safe_filename = sanitize_filename(filename)
        job_dir = self.processed_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        return job_dir / safe_filename

    def get_temp_path(self, job_id: str, filename: str) -> Path:
        """
        Get path for temporary file.

        Args:
            job_id: Job identifier
            filename: Name of the temp file

        Returns:
            Path for the temporary file
        """
        safe_filename = sanitize_filename(filename)
        job_dir = self.temp_dir / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        return job_dir / safe_filename

    def file_exists(self, file_path: str) -> bool:
        """
        Check if a file exists.

        Args:
            file_path: Path to the file

        Returns:
            True if file exists, False otherwise
        """
        return Path(file_path).exists()

    def get_file_size(self, file_path: str) -> int:
        """
        Get size of a file.

        Args:
            file_path: Path to the file

        Returns:
            File size in bytes
        """
        return Path(file_path).stat().st_size if self.file_exists(file_path) else 0

    def delete_file(self, file_path: str) -> bool:
        """
        Delete a file.

        Args:
            file_path: Path to the file

        Returns:
            True if deleted, False if not found
        """
        try:
            path = Path(file_path)
            if path.exists():
                path.unlink()
                logger.info(f"Deleted file: {file_path}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting file {file_path}: {str(e)}")
            return False

    def delete_job_files(self, job_id: str) -> None:
        """
        Delete all files associated with a job.

        Args:
            job_id: Job identifier
        """
        try:
            # Delete from all directories
            for base_dir in [self.upload_dir, self.processed_dir, self.temp_dir]:
                job_dir = base_dir / job_id
                if job_dir.exists():
                    shutil.rmtree(job_dir)
                    logger.info(f"Deleted job directory: {job_dir}")
        except Exception as e:
            logger.error(f"Error deleting job files for {job_id}: {str(e)}")

    def check_file_expiry(
        self,
        file_path: str,
        created_at: datetime
    ) -> bool:
        """
        Check if a file has expired.

        Args:
            file_path: Path to the file
            created_at: File creation timestamp

        Returns:
            True if expired, False otherwise
        """
        if not self.file_exists(file_path):
            return True

        expiry_seconds = settings.file_expiry_hours * 3600
        age_seconds = (datetime.utcnow() - created_at).total_seconds()

        return age_seconds > expiry_seconds

    def cleanup_expired_files(self) -> int:
        """
        Clean up expired files from all storage directories.

        Returns:
            Number of files deleted
        """
        deleted_count = 0
        expiry_seconds = settings.file_expiry_hours * 3600
        current_time = datetime.utcnow().timestamp()

        try:
            for base_dir in [self.upload_dir, self.processed_dir, self.temp_dir]:
                if not base_dir.exists():
                    continue

                # Iterate through job directories
                for job_dir in base_dir.iterdir():
                    if not job_dir.is_dir():
                        continue

                    # Check directory age
                    dir_age = current_time - job_dir.stat().st_mtime

                    if dir_age > expiry_seconds:
                        shutil.rmtree(job_dir)
                        deleted_count += 1
                        logger.info(f"Cleaned up expired directory: {job_dir}")

            logger.info(f"Cleanup completed: {deleted_count} directories removed")
            return deleted_count

        except Exception as e:
            logger.error(f"Error during cleanup: {str(e)}")
            return deleted_count

    def get_storage_stats(self) -> dict:
        """
        Get storage statistics.

        Returns:
            Dictionary with storage statistics
        """
        def get_dir_size(path: Path) -> int:
            """Calculate total size of directory."""
            total = 0
            try:
                for entry in path.rglob('*'):
                    if entry.is_file():
                        total += entry.stat().st_size
            except Exception:
                pass
            return total

        return {
            "uploads": {
                "size_bytes": get_dir_size(self.upload_dir),
                "count": len(list(self.upload_dir.rglob('*')))
            },
            "processed": {
                "size_bytes": get_dir_size(self.processed_dir),
                "count": len(list(self.processed_dir.rglob('*')))
            },
            "temp": {
                "size_bytes": get_dir_size(self.temp_dir),
                "count": len(list(self.temp_dir.rglob('*')))
            }
        }


# Global storage service instance
storage_service = StorageService()


def get_storage_service() -> StorageService:
    """Get storage service instance."""
    return storage_service
