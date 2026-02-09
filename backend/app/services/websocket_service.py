"""
WebSocket service for real-time progress updates.

This module manages WebSocket connections and broadcasts job progress
updates to connected clients.
"""

import logging
from typing import Dict, Optional, Any, List
import socketio

logger = logging.getLogger(__name__)


class WebSocketService:
    """
    Service for managing WebSocket connections and broadcasting updates.

    This service uses Socket.IO to handle WebSocket connections and provides
    room-based broadcasting for job-specific updates.
    """

    def __init__(self, sio: socketio.AsyncServer):
        """
        Initialize the WebSocket service.

        Args:
            sio: Socket.IO server instance
        """
        self.sio = sio
        self._connected_clients: Dict[str, set] = {}  # job_id -> set of session_ids

    async def broadcast_progress(
        self,
        job_id: str,
        progress: float,
        stage: str,
        message: Optional[str] = None,
        additional_data: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Broadcast progress update to all clients subscribed to a job.

        Args:
            job_id: Job ID
            progress: Progress percentage (0-100)
            stage: Current processing stage
            message: Optional status message
            additional_data: Optional additional data to include
        """
        try:
            # Determine status based on progress and stage
            if progress >= 100 or stage == "completed":
                status_value = "completed"
            elif stage == "failed":
                status_value = "failed"
            elif stage in ["parsing", "translating", "reconstructing", "finalizing"]:
                status_value = "processing"
            else:
                status_value = "pending"

            data = {
                "job_id": job_id,
                "progress": round(progress, 2),
                "stage": stage,
                "status": status_value,  # Add status field for frontend
                "message": message or f"Processing: {stage}",
                "timestamp": self._get_timestamp(),
            }

            # Add any additional data
            if additional_data:
                data.update(additional_data)

            # Emit to job-specific room
            await self.sio.emit(
                "job_progress",
                data,
                room=job_id
            )

            logger.info(
                f"Progress update sent for job {job_id}: "
                f"{progress}% - {stage}"
            )

        except Exception as e:
            logger.error(
                f"Failed to broadcast progress for job {job_id}: {e}",
                exc_info=True
            )

    async def broadcast_job_status(
        self,
        job_id: str,
        status: str,
        message: Optional[str] = None,
        error_message: Optional[str] = None,
        output_file: Optional[str] = None
    ) -> None:
        """
        Broadcast job status change to all clients subscribed to a job.

        Args:
            job_id: Job ID
            status: New job status
            message: Optional status message
            error_message: Optional error message (for failed jobs)
            output_file: Optional output file name (for completed jobs)
        """
        try:
            data = {
                "job_id": job_id,
                "status": status,
                "message": message or f"Job status: {status}",
                "timestamp": self._get_timestamp(),
            }

            if error_message:
                data["error_message"] = error_message

            if output_file:
                data["output_file"] = output_file

            # Emit to job-specific room
            await self.sio.emit(
                "job_status",
                data,
                room=job_id
            )

            logger.info(f"Status update sent for job {job_id}: {status}")

        except Exception as e:
            logger.error(
                f"Failed to broadcast status for job {job_id}: {e}",
                exc_info=True
            )

    async def broadcast_error(
        self,
        job_id: str,
        error_message: str,
        error_details: Optional[str] = None
    ) -> None:
        """
        Broadcast error to all clients subscribed to a job.

        Args:
            job_id: Job ID
            error_message: Error message
            error_details: Optional detailed error information
        """
        try:
            data = {
                "job_id": job_id,
                "error_message": error_message,
                "error_details": error_details,
                "timestamp": self._get_timestamp(),
            }

            # Emit to job-specific room
            await self.sio.emit(
                "job_error",
                data,
                room=job_id
            )

            logger.warning(f"Error broadcast for job {job_id}: {error_message}")

        except Exception as e:
            logger.error(
                f"Failed to broadcast error for job {job_id}: {e}",
                exc_info=True
            )

    async def subscribe_to_job(self, session_id: str, job_id: str) -> None:
        """
        Subscribe a client to job updates.

        Args:
            session_id: Client session ID
            job_id: Job ID to subscribe to
        """
        try:
            # Enter room for job-specific updates
            await self.sio.enter_room(session_id, job_id)

            # Track subscription
            if job_id not in self._connected_clients:
                self._connected_clients[job_id] = set()
            self._connected_clients[job_id].add(session_id)

            logger.info(
                f"Client {session_id} subscribed to job {job_id}. "
                f"Total subscribers: {len(self._connected_clients[job_id])}"
            )

        except Exception as e:
            logger.error(
                f"Failed to subscribe client {session_id} to job {job_id}: {e}",
                exc_info=True
            )

    async def unsubscribe_from_job(self, session_id: str, job_id: str) -> None:
        """
        Unsubscribe a client from job updates.

        Args:
            session_id: Client session ID
            job_id: Job ID to unsubscribe from
        """
        try:
            # Leave room
            await self.sio.leave_room(session_id, job_id)

            # Remove from tracking
            if job_id in self._connected_clients:
                self._connected_clients[job_id].discard(session_id)
                if not self._connected_clients[job_id]:
                    del self._connected_clients[job_id]

            logger.info(f"Client {session_id} unsubscribed from job {job_id}")

        except Exception as e:
            logger.error(
                f"Failed to unsubscribe client {session_id} from job {job_id}: {e}",
                exc_info=True
            )

    async def handle_disconnect(self, session_id: str) -> None:
        """
        Handle client disconnection and cleanup subscriptions.

        Args:
            session_id: Disconnected client session ID
        """
        try:
            # Remove from all job subscriptions
            for job_id in list(self._connected_clients.keys()):
                if session_id in self._connected_clients[job_id]:
                    self._connected_clients[job_id].discard(session_id)
                    if not self._connected_clients[job_id]:
                        del self._connected_clients[job_id]

            logger.info(f"Client {session_id} disconnected and cleaned up")

        except Exception as e:
            logger.error(
                f"Error handling disconnect for client {session_id}: {e}",
                exc_info=True
            )

    def get_subscriber_count(self, job_id: str) -> int:
        """
        Get number of subscribers for a job.

        Args:
            job_id: Job ID

        Returns:
            Number of active subscribers
        """
        return len(self._connected_clients.get(job_id, set()))

    def get_all_subscriptions(self) -> Dict[str, int]:
        """
        Get subscription counts for all jobs.

        Returns:
            Dictionary mapping job_id to subscriber count
        """
        return {
            job_id: len(clients)
            for job_id, clients in self._connected_clients.items()
        }

    async def broadcast_extracted_text(
        self,
        job_id: str,
        extracted_text: str,
        text_length: int,
        file_type: str
    ) -> None:
        """
        Broadcast extracted text from file parsing.

        Args:
            job_id: Job ID
            extracted_text: Extracted text from the file
            text_length: Total length of extracted text
            file_type: Type of file processed
        """
        try:
            data = {
                "job_id": job_id,
                "extracted_text": extracted_text[:1000] if extracted_text else "",  # First 1000 chars
                "text_length": text_length,
                "file_type": file_type,
                "stage": "extracted",
                "timestamp": self._get_timestamp(),
            }

            await self.sio.emit("extracted_text", data, room=job_id)

            logger.info(
                f"Extracted text sent for job {job_id}: "
                f"{text_length} characters from {file_type}"
            )
        except Exception as e:
            logger.error(
                f"Failed to broadcast extracted text for job {job_id}: {e}",
                exc_info=True
            )

    async def broadcast_translation_chunk(
        self,
        job_id: str,
        chunk_index: int,
        total_chunks: int,
        original_text: str,
        translated_text: str,
        progress: float
    ) -> None:
        """
        Broadcast translation chunk update with original and translated text.

        Args:
            job_id: Job ID
            chunk_index: Current chunk index (0-based)
            total_chunks: Total number of chunks
            original_text: Original text chunk
            translated_text: Translated text chunk
            progress: Overall progress percentage
        """
        try:
            data = {
                "job_id": job_id,
                "chunk_index": chunk_index,
                "total_chunks": total_chunks,
                "original_text": original_text[:500] if original_text else "",  # Limit to 500 chars
                "translated_text": translated_text[:500] if translated_text else "",
                "progress": round(progress, 2),
                "stage": "translating",
                "timestamp": self._get_timestamp(),
            }

            await self.sio.emit("translation_chunk", data, room=job_id)

            logger.info(
                f"Translation chunk sent for job {job_id}: "
                f"chunk {chunk_index + 1}/{total_chunks}"
            )
        except Exception as e:
            logger.error(
                f"Failed to broadcast translation chunk for job {job_id}: {e}",
                exc_info=True
            )

    async def broadcast_segment_status(
        self,
        job_id: str,
        segment_id: str,
        status: str,
        translated_text: Optional[str] = None,
        error: Optional[str] = None
    ) -> None:
        """
        Broadcast segment status update for real-time UI tracking.

        Args:
            job_id: Job ID
            segment_id: Unique segment identifier
            status: Segment status (extracted, queued, translating, translated, failed, inserted)
            translated_text: Optional translated text preview (first 100 chars)
            error: Optional error message if status is 'failed'
        """
        try:
            data = {
                "job_id": job_id,
                "segment_id": segment_id,
                "status": status,
                "timestamp": self._get_timestamp(),
            }

            if translated_text:
                data["translated_text"] = translated_text[:100]

            if error:
                data["error"] = error

            await self.sio.emit("segment_status", data, room=job_id)

            logger.debug(f"Segment status update for {segment_id}: {status}")

        except Exception as e:
            logger.error(
                f"Failed to broadcast segment status for {segment_id}: {e}",
                exc_info=True
            )

    async def broadcast_extraction_complete(
        self,
        job_id: str,
        total_segments: int,
        total_chars: int,
        segments_preview: List[Dict[str, Any]]
    ) -> None:
        """
        Broadcast extraction completion with segment summary.

        Args:
            job_id: Job ID
            total_segments: Total number of segments extracted
            total_chars: Total character count
            segments_preview: List of first few segments for preview
        """
        try:
            data = {
                "job_id": job_id,
                "total_segments": total_segments,
                "total_chars": total_chars,
                "segments_preview": segments_preview,
                "stage": "extraction_complete",
                "timestamp": self._get_timestamp(),
            }

            await self.sio.emit("extraction_complete", data, room=job_id)

            logger.info(
                f"Extraction complete for job {job_id}: "
                f"{total_segments} segments, {total_chars} chars"
            )

        except Exception as e:
            logger.error(
                f"Failed to broadcast extraction complete for job {job_id}: {e}",
                exc_info=True
            )

    async def broadcast_segment_translation(
        self,
        job_id: str,
        segment_id: str,
        segment_index: int,
        total_segments: int,
        original_text: str,
        translated_text: str,
        detected_language: str,
        progress: float
    ) -> None:
        """
        Broadcast segment translation update with original and translated text.

        Args:
            job_id: Job ID
            segment_id: Unique segment identifier
            segment_index: Current segment index (0-based)
            total_segments: Total number of segments
            original_text: Original segment text
            translated_text: Translated segment text
            detected_language: Detected source language code
            progress: Overall progress percentage
        """
        try:
            data = {
                "job_id": job_id,
                "segment_id": segment_id,
                "segment_index": segment_index,
                "total_segments": total_segments,
                "original_text": original_text[:300] if original_text else "",
                "translated_text": translated_text[:300] if translated_text else "",
                "detected_language": detected_language,
                "progress": round(progress, 2),
                "stage": "translating",
                "timestamp": self._get_timestamp(),
            }

            await self.sio.emit("segment_translation", data, room=job_id)

            logger.debug(
                f"Segment translation sent for job {job_id}: "
                f"segment {segment_index + 1}/{total_segments}"
            )
        except Exception as e:
            logger.error(
                f"Failed to broadcast segment translation for job {job_id}: {e}",
                exc_info=True
            )

    @staticmethod
    def _get_timestamp() -> str:
        """
        Get current timestamp in ISO format.

        Returns:
            ISO formatted timestamp string
        """
        from datetime import datetime
        return datetime.utcnow().isoformat() + "Z"


# Global WebSocket service instance (initialized in main.py)
_websocket_service: Optional[WebSocketService] = None


def init_websocket_service(sio: socketio.AsyncServer) -> WebSocketService:
    """
    Initialize the global WebSocket service instance.

    Args:
        sio: Socket.IO server instance

    Returns:
        Initialized WebSocket service
    """
    global _websocket_service
    _websocket_service = WebSocketService(sio)
    return _websocket_service


def get_websocket_service() -> Optional[WebSocketService]:
    """
    Get the global WebSocket service instance.

    Returns:
        WebSocket service instance or None if not initialized
    """
    return _websocket_service


# Synchronous wrapper for use in Celery tasks
def broadcast_progress_sync(
    job_id: str,
    progress: float,
    stage: str,
    message: Optional[str] = None,
    additional_data: Optional[Dict[str, Any]] = None
) -> None:
    """
    Synchronous wrapper for broadcasting progress (for use in Celery tasks).

    This function uses HTTP callbacks to broadcast progress updates to the FastAPI server,
    which then broadcasts them to WebSocket clients. This solves the problem of Celery
    workers running in separate processes without access to the WebSocket service.

    Args:
        job_id: Job ID
        progress: Progress percentage (0-100)
        stage: Current processing stage
        message: Optional status message
        additional_data: Optional additional data
    """
    import requests

    logger.info(f"Broadcasting progress for job {job_id}: {progress}% - {stage} - {message}")

    try:
        # POST to internal endpoint in FastAPI server
        response = requests.post(
            "http://localhost:8000/api/v1/internal/broadcast-progress",
            json={
                "job_id": job_id,
                "progress": progress,
                "stage": stage,
                "message": message,
                "additional_data": additional_data
            },
            timeout=5  # Increased timeout to handle potential network delays
        )

        if response.status_code != 200:
            logger.error(f"Failed to broadcast progress for job {job_id}: HTTP {response.status_code}, Response: {response.text}")
        else:
            logger.info(f"Successfully broadcast progress for job {job_id}: {progress}%")

    except requests.exceptions.RequestException as e:
        # Don't fail the task if broadcast fails - just log it
        logger.error(f"Failed to broadcast progress for job {job_id}: {e}", exc_info=True)


def broadcast_job_status_sync(
    job_id: str,
    status: str,
    message: Optional[str] = None,
    error_message: Optional[str] = None,
    output_file: Optional[str] = None
) -> None:
    """
    Synchronous wrapper for broadcasting job status (for use in Celery tasks).

    Args:
        job_id: Job ID
        status: New job status
        message: Optional status message
        error_message: Optional error message
        output_file: Optional output file name
    """
    import requests

    logger.info(f"Broadcasting status for job {job_id}: {status} - {message}")

    try:
        response = requests.post(
            "http://localhost:8000/api/v1/internal/broadcast-status",
            json={
                "job_id": job_id,
                "status": status,
                "message": message,
                "error_message": error_message,
                "output_file": output_file
            },
            timeout=5
        )

        if response.status_code != 200:
            logger.error(f"Failed to broadcast status for job {job_id}: HTTP {response.status_code}, Response: {response.text}")
        else:
            logger.info(f"Successfully broadcast status for job {job_id}: {status}")

    except requests.exceptions.RequestException as e:
        logger.error(f"Failed to broadcast status for job {job_id}: {e}", exc_info=True)


def broadcast_extracted_text_sync(
    job_id: str,
    extracted_text: str,
    text_length: int,
    file_type: str
) -> None:
    """
    Synchronous wrapper for broadcasting extracted text (for use in Celery tasks).

    Args:
        job_id: Job ID
        extracted_text: Extracted text from the file
        text_length: Total length of extracted text
        file_type: Type of file processed
    """
    import requests

    try:
        response = requests.post(
            "http://localhost:8000/api/v1/internal/broadcast-extracted-text",
            json={
                "job_id": job_id,
                "extracted_text": extracted_text,
                "text_length": text_length,
                "file_type": file_type
            },
            timeout=1
        )

        if response.status_code != 200:
            logger.warning(f"Failed to broadcast extracted text for job {job_id}: HTTP {response.status_code}")

    except requests.exceptions.RequestException as e:
        logger.warning(f"Failed to broadcast extracted text for job {job_id}: {e}")


def broadcast_translation_chunk_sync(
    job_id: str,
    chunk_index: int,
    total_chunks: int,
    original_text: str,
    translated_text: str,
    progress: float
) -> None:
    """
    Synchronous wrapper for broadcasting translation chunks (for use in Celery tasks).

    Args:
        job_id: Job ID
        chunk_index: Current chunk index (0-based)
        total_chunks: Total number of chunks
        original_text: Original text chunk
        translated_text: Translated text chunk
        progress: Overall progress percentage
    """
    import requests

    try:
        response = requests.post(
            "http://localhost:8000/api/v1/internal/broadcast-translation-chunk",
            json={
                "job_id": job_id,
                "chunk_index": chunk_index,
                "total_chunks": total_chunks,
                "original_text": original_text,
                "translated_text": translated_text,
                "progress": progress
            },
            timeout=1
        )

        if response.status_code != 200:
            logger.warning(f"Failed to broadcast translation chunk for job {job_id}: HTTP {response.status_code}")

    except requests.exceptions.RequestException as e:
        logger.warning(f"Failed to broadcast translation chunk for job {job_id}: {e}")


def broadcast_segment_translation_sync(
    job_id: str,
    segment_id: str,
    segment_index: int,
    total_segments: int,
    original_text: str,
    translated_text: str,
    detected_language: str,
    progress: float
) -> None:
    """
    Synchronous wrapper for broadcasting segment translations (for use in Celery tasks).

    Args:
        job_id: Job ID
        segment_id: Unique segment identifier
        segment_index: Current segment index (0-based)
        total_segments: Total number of segments
        original_text: Original segment text
        translated_text: Translated segment text
        detected_language: Detected source language code
        progress: Overall progress percentage
    """
    import requests

    try:
        response = requests.post(
            "http://localhost:8000/api/v1/internal/broadcast-segment-translation",
            json={
                "job_id": job_id,
                "segment_id": segment_id,
                "segment_index": segment_index,
                "total_segments": total_segments,
                "original_text": original_text[:300] if original_text else "",  # Limit to 300 chars for UI
                "translated_text": translated_text[:300] if translated_text else "",
                "detected_language": detected_language,
                "progress": progress
            },
            timeout=1
        )

        if response.status_code != 200:
            logger.warning(f"Failed to broadcast segment translation for job {job_id}: HTTP {response.status_code}")

    except requests.exceptions.RequestException as e:
        logger.warning(f"Failed to broadcast segment translation for job {job_id}: {e}")
