"""
Celery application configuration.

This module configures Celery for asynchronous task processing with Redis as
the message broker and result backend.
"""

import logging
from celery import Celery
from celery.signals import task_prerun, task_postrun, task_failure
from kombu import Exchange, Queue
from app.config import settings

# Configure logging
logger = logging.getLogger(__name__)

# Initialize Celery application
celery_app = Celery(
    "translation_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.workers.tasks"]
)

# Celery configuration
celery_app.conf.update(
    # Task settings
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,

    # Task time limits
    task_time_limit=settings.celery_task_time_limit,  # Hard limit: 1 hour
    task_soft_time_limit=settings.celery_task_soft_time_limit,  # Soft limit: 55 minutes

    # Task execution settings
    task_acks_late=True,  # Acknowledge tasks after completion
    task_reject_on_worker_lost=True,  # Reject tasks if worker dies

    # Retry settings
    task_autoretry_for=(Exception,),
    task_retry_kwargs={
        "max_retries": settings.celery_task_max_retries,
        "countdown": settings.celery_task_retry_backoff,  # Initial retry delay
    },
    task_retry_backoff=True,  # Exponential backoff
    task_retry_backoff_max=600,  # Max 10 minutes between retries
    task_retry_jitter=True,  # Add random jitter to backoff

    # Worker settings
    worker_prefetch_multiplier=1,  # Only prefetch one task at a time
    worker_max_tasks_per_child=50,  # Restart worker after 50 tasks (prevent memory leaks)
    worker_concurrency=settings.celery_worker_concurrency,

    # Result backend settings
    result_expires=3600,  # Results expire after 1 hour
    result_backend_transport_options={
        "master_name": "mymaster",
        "socket_keepalive": True,
        "socket_keepalive_options": {
            1: 1,  # TCP_KEEPIDLE
            2: 1,  # TCP_KEEPINTVL
            3: 5,  # TCP_KEEPCNT
        },
    },

    # Broker settings
    broker_connection_retry_on_startup=True,
    broker_connection_retry=True,
    broker_connection_max_retries=10,

    # Task routing
    task_routes={
        "app.workers.tasks.process_translation_job": {"queue": "translation"},
        "app.workers.tasks.cleanup_expired_files": {"queue": "maintenance"},
    },

    # Queue definitions
    task_queues=(
        Queue(
            "translation",
            Exchange("translation"),
            routing_key="translation",
            queue_arguments={"x-max-priority": 10},
        ),
        Queue(
            "maintenance",
            Exchange("maintenance"),
            routing_key="maintenance",
        ),
    ),

    # Task priority settings
    task_default_priority=5,
    task_inherit_parent_priority=True,

    # Beat schedule for periodic tasks
    beat_schedule={
        "cleanup-expired-files": {
            "task": "app.workers.tasks.cleanup_expired_files",
            "schedule": 3600.0,  # Run every hour
            "options": {"queue": "maintenance"},
        },
    },

    # Logging
    worker_log_format="[%(asctime)s: %(levelname)s/%(processName)s] %(message)s",
    worker_task_log_format="[%(asctime)s: %(levelname)s/%(processName)s][%(task_name)s(%(task_id)s)] %(message)s",
)


@task_prerun.connect
def task_prerun_handler(sender=None, task_id=None, task=None, args=None, kwargs=None, **extra):
    """
    Handler called before a task is executed.

    Args:
        sender: Task class
        task_id: Unique task ID
        task: Task instance
        args: Task positional arguments
        kwargs: Task keyword arguments
        extra: Additional arguments
    """
    logger.info(f"Task {task.name} [{task_id}] starting with args: {args}, kwargs: {kwargs}")


@task_postrun.connect
def task_postrun_handler(
    sender=None,
    task_id=None,
    task=None,
    args=None,
    kwargs=None,
    retval=None,
    **extra
):
    """
    Handler called after a task is executed successfully.

    Args:
        sender: Task class
        task_id: Unique task ID
        task: Task instance
        args: Task positional arguments
        kwargs: Task keyword arguments
        retval: Task return value
        extra: Additional arguments
    """
    logger.info(f"Task {task.name} [{task_id}] completed successfully")


@task_failure.connect
def task_failure_handler(
    sender=None,
    task_id=None,
    exception=None,
    args=None,
    kwargs=None,
    traceback=None,
    einfo=None,
    **extra
):
    """
    Handler called when a task fails.

    Args:
        sender: Task class
        task_id: Unique task ID
        exception: Exception instance
        args: Task positional arguments
        kwargs: Task keyword arguments
        traceback: Traceback string
        einfo: Exception info
        extra: Additional arguments
    """
    logger.error(
        f"Task {sender.name} [{task_id}] failed with exception: {exception}",
        exc_info=einfo,
        extra={
            "task_id": task_id,
            "args": args,
            "kwargs": kwargs,
            "traceback": traceback,
        }
    )


# Health check function
def check_celery_health() -> dict:
    """
    Check Celery worker health.

    Returns:
        Dictionary with health status information
    """
    try:
        # Check if workers are available
        inspect = celery_app.control.inspect()
        stats = inspect.stats()

        if not stats:
            return {
                "status": "unhealthy",
                "message": "No Celery workers available",
                "workers": 0
            }

        active_workers = len(stats)

        return {
            "status": "healthy",
            "message": f"{active_workers} worker(s) active",
            "workers": active_workers,
            "worker_details": stats
        }
    except Exception as e:
        logger.error(f"Celery health check failed: {e}")
        return {
            "status": "unhealthy",
            "message": str(e),
            "workers": 0
        }


if __name__ == "__main__":
    # For testing/debugging: Run worker directly
    celery_app.start()
