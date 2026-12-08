"""Background job status, cancellation, and SSE streaming endpoints."""

from typing import List

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.models.entities import BackgroundJob, User
from app.schemas.common import JobResponse
from app.workers.job_manager import stream_job_events

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("", response_model=List[JobResponse])
def list_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    jobs = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.user_id == current_user.id)
        .order_by(BackgroundJob.created_at.desc())
        .limit(50)
        .all()
    )
    return [JobResponse.model_validate(j) for j in jobs]


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.id == job_id, BackgroundJob.user_id == current_user.id)
        .first()
    )
    if not job:
        raise NotFoundError("Background job not found.")
    return JobResponse.model_validate(job)


@router.post("/{job_id}/cancel", response_model=JobResponse)
def cancel_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    job = (
        db.query(BackgroundJob)
        .filter(BackgroundJob.id == job_id, BackgroundJob.user_id == current_user.id)
        .first()
    )
    if not job:
        raise NotFoundError("Background job not found.")
    if job.status in ("queued", "running"):
        job.cancel_requested = True
        job.message = "Cancellation requested..."
        db.commit()
        db.refresh(job)
    return JobResponse.model_validate(job)


@router.get("/{job_id}/stream")
async def stream_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
):
    return StreamingResponse(
        stream_job_events(job_id, current_user.id),
        media_type="text/event-stream",
    )
