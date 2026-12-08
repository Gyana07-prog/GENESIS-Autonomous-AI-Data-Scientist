"""In-process background job manager with persisted status, cancellation, and live progress."""

import asyncio
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session

from app.core.logging import setup_logging
from app.database.session import SessionLocal
from app.models.entities import BackgroundJob

logger = setup_logging()
_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="genesis-worker")
_job_lock = threading.Lock()


def create_job(
    db: Session,
    user_id: str,
    job_type: str,
    project_id: Optional[str] = None,
    initial_message: str = "Queued",
) -> BackgroundJob:
    job = BackgroundJob(
        user_id=user_id,
        project_id=project_id,
        job_type=job_type,
        status="queued",
        progress=0,
        message=initial_message,
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def update_job_progress(
    job_id: str,
    progress: int,
    message: str,
    status: Optional[str] = None,
) -> bool:
    """Update job progress; returns False if cancellation was requested."""
    db = SessionLocal()
    try:
        job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
        if not job:
            return False
        if job.cancel_requested:
            job.status = "cancelled"
            job.message = "Cancelled by user"
            job.completed_at = datetime.now(timezone.utc)
            db.commit()
            return False
        job.progress = max(0, min(100, progress))
        job.message = message[:255]
        if status:
            job.status = status
        db.commit()
        return True
    finally:
        db.close()


def submit_background_job(
    job_id: str,
    task_fn: Callable[[str, Callable[[int, str], bool]], Dict[str, Any]],
) -> None:
    """Run task_fn(job_id, progress_cb) in the worker thread pool."""

    def _runner():
        db = SessionLocal()
        try:
            job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
            if not job:
                return
            if job.cancel_requested:
                job.status = "cancelled"
                job.completed_at = datetime.now(timezone.utc)
                db.commit()
                return
            job.status = "running"
            job.started_at = datetime.now(timezone.utc)
            job.message = "Starting execution..."
            db.commit()
        finally:
            db.close()

        def progress_cb(pct: int, msg: str) -> bool:
            return update_job_progress(job_id, pct, msg)

        try:
            result = task_fn(job_id, progress_cb)
            db = SessionLocal()
            try:
                job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
                if job:
                    if job.cancel_requested or job.status == "cancelled":
                        job.status = "cancelled"
                        job.message = "Cancelled by user"
                    else:
                        job.status = "completed"
                        job.progress = 100
                        job.message = "Completed successfully"
                        job.result_json = result
                    job.completed_at = datetime.now(timezone.utc)
                    db.commit()
            finally:
                db.close()
        except Exception as exc:
            logger.exception("Background job %s failed: %s", job_id, exc)
            db = SessionLocal()
            try:
                job = db.query(BackgroundJob).filter(BackgroundJob.id == job_id).first()
                if job:
                    job.status = "failed"
                    job.error_message = str(exc)
                    job.message = f"Failed: {str(exc)[:200]}"
                    job.completed_at = datetime.now(timezone.utc)
                    db.commit()
            finally:
                db.close()

    _executor.submit(_runner)


async def stream_job_events(job_id: str, user_id: str):
    """Async generator yielding Server-Sent Events for a background job."""
    while True:
        db = SessionLocal()
        try:
            job = (
                db.query(BackgroundJob)
                .filter(BackgroundJob.id == job_id, BackgroundJob.user_id == user_id)
                .first()
            )
            if not job:
                yield f"data: {{\"error\": \"Job not found\"}}\n\n"
                break
            payload = {
                "id": job.id,
                "status": job.status,
                "progress": job.progress,
                "message": job.message,
                "error_message": job.error_message,
            }
            import json
            yield f"data: {json.dumps(payload)}\n\n"
            if job.status in ("completed", "failed", "cancelled"):
                break
        finally:
            db.close()
        await asyncio.sleep(0.5)
