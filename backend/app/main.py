"""
FastAPI application entry point for the file translation service.
Includes WebSocket support via Socket.IO for real-time progress updates.
"""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from contextlib import asynccontextmanager
import socketio
from app.config import settings
from app.utils.logger import setup_logging, get_logger
from app.services.job_service import init_db
from app.services.websocket_service import init_websocket_service, get_websocket_service
from app.api.routes import health, upload, jobs, download
from app.api.middleware.error_handler import (
    validation_exception_handler,
    http_exception_handler,
    general_exception_handler
)


# Setup logging
setup_logging(
    log_level="DEBUG" if settings.debug else "INFO"
)
logger = get_logger()

# Initialize Socket.IO server
sio = socketio.AsyncServer(
    async_mode="asgi",
    cors_allowed_origins="*",  # Allow all origins
    logger=True,  # Enable logging to debug
    engineio_logger=True,
    ping_timeout=60,
    ping_interval=25
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # Startup
    logger.info("Starting translation service...")
    logger.info(f"Environment: {settings.app_env}")
    logger.info(f"Debug mode: {settings.debug}")

    # Initialize database
    init_db()
    logger.info("Database initialized")

    # Initialize WebSocket service
    ws_service = init_websocket_service(sio)
    logger.info("WebSocket service initialized")

    # Log storage paths
    logger.info(f"Upload directory: {settings.upload_dir}")
    logger.info(f"Processed directory: {settings.processed_dir}")
    logger.info(f"Temp directory: {settings.temp_dir}")

    yield

    # Shutdown
    logger.info("Shutting down translation service...")


# Create FastAPI application
app = FastAPI(
    title="File Translation Service",
    description=(
        "AI-powered translation platform for documents and voice recordings "
        "with format preservation"
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.api_v1_prefix}/openapi.json"
)


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request logging middleware
@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests."""
    logger.info(f"{request.method} {request.url.path}")
    response = await call_next(request)
    logger.info(f"{request.method} {request.url.path} - {response.status_code}")
    return response


# Register exception handlers
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(Exception, general_exception_handler)


# Register routers
app.include_router(health.router, prefix=settings.api_v1_prefix)
app.include_router(upload.router, prefix=settings.api_v1_prefix)
app.include_router(jobs.router, prefix=settings.api_v1_prefix)
app.include_router(download.router, prefix=settings.api_v1_prefix)


# Wrap Socket.IO with ASGI app
socket_app = socketio.ASGIApp(
    socketio_server=sio,
    other_asgi_app=app
)


# Socket.IO event handlers
@sio.event
async def connect(sid, environ, auth):
    """Handle client WebSocket connection."""
    logger.info(f"Client connected: {sid}")
    await sio.emit("connected", {"message": "Connected to translation service"}, room=sid)


@sio.event
async def disconnect(sid):
    """Handle client WebSocket disconnection."""
    logger.info(f"Client disconnected: {sid}")
    ws_service = get_websocket_service()
    if ws_service:
        await ws_service.handle_disconnect(sid)


@sio.event
async def subscribe_job(sid, data):
    """Handle job subscription request from client."""
    job_id = data.get("job_id")
    if not job_id:
        await sio.emit("error", {"message": "job_id is required"}, room=sid)
        return

    logger.info(f"Client {sid} subscribing to job {job_id}")
    ws_service = get_websocket_service()
    if ws_service:
        await ws_service.subscribe_to_job(sid, job_id)
        await sio.emit(
            "subscribed",
            {"job_id": job_id, "message": f"Subscribed to job {job_id}"},
            room=sid
        )
    else:
        await sio.emit("error", {"message": "WebSocket service not available"}, room=sid)


@sio.event
async def unsubscribe_job(sid, data):
    """Handle job unsubscription request from client."""
    job_id = data.get("job_id")
    if not job_id:
        await sio.emit("error", {"message": "job_id is required"}, room=sid)
        return

    logger.info(f"Client {sid} unsubscribing from job {job_id}")
    ws_service = get_websocket_service()
    if ws_service:
        await ws_service.unsubscribe_from_job(sid, job_id)
        await sio.emit(
            "unsubscribed",
            {"job_id": job_id, "message": f"Unsubscribed from job {job_id}"},
            room=sid
        )


@sio.event
async def ping(sid):
    """Handle ping request for keepalive."""
    await sio.emit("pong", {}, room=sid)


# Additional WebSocket stats endpoint
@app.get(f"{settings.api_v1_prefix}/ws/stats")
async def websocket_stats():
    """Get WebSocket connection statistics."""
    ws_service = get_websocket_service()
    if not ws_service:
        return {"error": "WebSocket service not initialized"}

    subscriptions = ws_service.get_all_subscriptions()
    return {
        "total_subscriptions": len(subscriptions),
        "active_jobs": list(subscriptions.keys()),
        "subscriptions": subscriptions
    }


# Internal endpoints for Celery workers to broadcast updates
@app.post(f"{settings.api_v1_prefix}/internal/broadcast-progress")
async def internal_broadcast_progress(request: Request):
    """
    Internal endpoint for Celery workers to broadcast progress updates.
    This allows workers to send progress updates via HTTP POST instead of
    direct WebSocket access (which doesn't work across processes).

    IMPORTANT: This also updates the database so job status endpoint returns current progress.
    """
    from app.services.job_service import JobService, SessionLocal

    data = await request.json()
    job_id = data.get("job_id")
    progress = data.get("progress")

    # Update database with current progress
    db = SessionLocal()
    try:
        job_service = JobService(db)
        job = job_service.get_job(job_id)
        if job:
            # Only update progress, keep current status
            job_service.update_job_status(
                job_id=job_id,
                status=job.status,
                progress=progress
            )
    except Exception as e:
        logger.error(f"Failed to update job progress in database: {e}")
    finally:
        db.close()

    # Broadcast via WebSocket
    ws_service = get_websocket_service()
    if ws_service:
        await ws_service.broadcast_progress(
            job_id=job_id,
            progress=progress,
            stage=data.get("stage"),
            message=data.get("message"),
            additional_data=data.get("additional_data")
        )
        return {"success": True}
    else:
        logger.warning("WebSocket service not available for internal broadcast")
        return {"success": False, "error": "WebSocket service not available"}


@app.post(f"{settings.api_v1_prefix}/internal/broadcast-status")
async def internal_broadcast_status(request: Request):
    """
    Internal endpoint for Celery workers to broadcast job status updates.

    IMPORTANT: This also updates the database so job status endpoint returns current status.
    """
    from app.services.job_service import JobService, SessionLocal
    from app.models.job import JobStatus

    data = await request.json()
    job_id = data.get("job_id")
    status_str = data.get("status")

    # Update database with current status
    db = SessionLocal()
    try:
        job_service = JobService(db)
        # Convert string status to JobStatus enum
        status_enum = JobStatus(status_str)
        job_service.update_job_status(
            job_id=job_id,
            status=status_enum,
            error_message=data.get("error_message")
        )
    except Exception as e:
        logger.error(f"Failed to update job status in database: {e}")
    finally:
        db.close()

    # Broadcast via WebSocket
    ws_service = get_websocket_service()
    if ws_service:
        await ws_service.broadcast_job_status(
            job_id=job_id,
            status=status_str,
            message=data.get("message"),
            error_message=data.get("error_message"),
            output_file=data.get("output_file")
        )
        return {"success": True}
    else:
        return {"success": False, "error": "WebSocket service not available"}


@app.post(f"{settings.api_v1_prefix}/internal/broadcast-extracted-text")
async def internal_broadcast_extracted_text(request: Request):
    """Internal endpoint for Celery workers to broadcast extracted text."""
    data = await request.json()
    ws_service = get_websocket_service()

    if ws_service:
        await ws_service.broadcast_extracted_text(
            job_id=data.get("job_id"),
            extracted_text=data.get("extracted_text"),
            text_length=data.get("text_length"),
            file_type=data.get("file_type")
        )
        return {"success": True}
    else:
        return {"success": False, "error": "WebSocket service not available"}


@app.post(f"{settings.api_v1_prefix}/internal/broadcast-translation-chunk")
async def internal_broadcast_translation_chunk(request: Request):
    """Internal endpoint for Celery workers to broadcast translation chunks."""
    data = await request.json()
    ws_service = get_websocket_service()

    if ws_service:
        await ws_service.broadcast_translation_chunk(
            job_id=data.get("job_id"),
            chunk_index=data.get("chunk_index"),
            total_chunks=data.get("total_chunks"),
            original_text=data.get("original_text"),
            translated_text=data.get("translated_text"),
            progress=data.get("progress")
        )
        return {"success": True}
    else:
        return {"success": False, "error": "WebSocket service not available"}


@app.post(f"{settings.api_v1_prefix}/internal/broadcast-segment-translation")
async def internal_broadcast_segment_translation(request: Request):
    """Internal endpoint for Celery workers to broadcast segment translations."""
    data = await request.json()
    ws_service = get_websocket_service()

    if ws_service:
        await ws_service.broadcast_segment_translation(
            job_id=data.get("job_id"),
            segment_id=data.get("segment_id"),
            segment_index=data.get("segment_index"),
            total_segments=data.get("total_segments"),
            original_text=data.get("original_text"),
            translated_text=data.get("translated_text"),
            detected_language=data.get("detected_language"),
            progress=data.get("progress")
        )
        return {"success": True}
    else:
        return {"success": False, "error": "WebSocket service not available"}


# Root endpoint
@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": "File Translation Service",
        "version": "1.0.0",
        "status": "operational",
        "documentation": "/docs",
        "api_version": settings.api_v1_prefix,
        "websocket": "enabled"
    }


if __name__ == "__main__":
    import uvicorn

    # Run with Socket.IO support
    uvicorn.run(
        "app.main:socket_app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
        log_level="info"
    )
