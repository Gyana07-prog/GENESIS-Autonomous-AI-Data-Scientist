"""Project management and dashboard summary endpoints."""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project, record_audit_log
from app.database.session import get_db
from app.models.entities import (
    AuditLog,
    BackgroundJob,
    Dataset,
    Experiment,
    MLModel,
    Project,
    User,
)
from app.schemas.common import ProjectCreate, ProjectResponse, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = Project(
        owner_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    record_audit_log(db, current_user.id, "project.create", "project", project.id, {"name": project.name})
    return ProjectResponse.model_validate(project)


@router.get("", response_model=List[ProjectResponse])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    projects = (
        db.query(Project)
        .filter(Project.owner_id == current_user.id)
        .order_by(Project.updated_at.desc())
        .all()
    )
    return [ProjectResponse.model_validate(p) for p in projects]


@router.get("/dashboard/summary")
def dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project_ids = [
        row[0] for row in db.query(Project.id).filter(Project.owner_id == current_user.id).all()
    ]
    dataset_count = (
        db.query(func.count(Dataset.id)).filter(Dataset.project_id.in_(project_ids)).scalar()
        if project_ids
        else 0
    )
    experiment_count = (
        db.query(func.count(Experiment.id)).filter(Experiment.project_id.in_(project_ids)).scalar()
        if project_ids
        else 0
    )
    model_count = (
        db.query(func.count(MLModel.id)).filter(MLModel.project_id.in_(project_ids)).scalar()
        if project_ids
        else 0
    )
    active_jobs = (
        db.query(func.count(BackgroundJob.id))
        .filter(BackgroundJob.user_id == current_user.id, BackgroundJob.status.in_(["queued", "running"]))
        .scalar()
    )
    recent_logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == current_user.id)
        .order_by(AuditLog.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "project_count": len(project_ids),
        "dataset_count": dataset_count or 0,
        "experiment_count": experiment_count or 0,
        "model_count": model_count or 0,
        "active_jobs": active_jobs or 0,
        "recent_activities": [
            {
                "id": log.id,
                "action": log.action,
                "resource_type": log.resource_type,
                "resource_id": log.resource_id,
                "details": log.details_json,
                "created_at": log.created_at.isoformat(),
            }
            for log in recent_logs
        ],
    }


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(project: Project = Depends(get_owned_project)):
    return ProjectResponse.model_validate(project)


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    payload: ProjectUpdate,
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description
    if payload.status is not None:
        project.status = payload.status
    db.commit()
    db.refresh(project)
    record_audit_log(db, current_user.id, "project.update", "project", project.id)
    return ProjectResponse.model_validate(project)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project: Project = Depends(get_owned_project),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    record_audit_log(db, current_user.id, "project.delete", "project", project.id, {"name": project.name})
    db.delete(project)
    db.commit()
