"""Model Monitoring, Drift Detection, Retraining Proposals, Forecasting & Anomaly Detection routes."""

from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_audit_log
from app.core.exceptions import ForbiddenError, NotFoundError
from app.data_engine.loaders import load_dataframe
from app.database.session import get_db
from app.ml_engine.advanced import run_anomaly_detection, run_forecasting
from app.models.entities import (
    ApprovalRequest,
    Dataset,
    DatasetVersion,
    Experiment,
    MLModel,
    MonitoringEvent,
    Prediction,
    Project,
    User,
)
from app.monitoring.drift import detect_data_drift

router = APIRouter(tags=["Monitoring & Advanced Analytics"])


class DriftCheckRequest(BaseModel):
    current_records: List[Dict[str, Any]]


class ForecastRequest(BaseModel):
    dataset_id: str
    date_column: str
    target_column: str
    horizon: int = Field(default=12, ge=1, le=90)


class AnomalyRequest(BaseModel):
    dataset_id: str
    contamination: float = Field(default=0.05, ge=0.01, le=0.25)


def _get_owned_model(model_id: str, user: User, db: Session) -> MLModel:
    model = db.query(MLModel).filter(MLModel.id == model_id).first()
    if not model:
        raise NotFoundError("Model not found.")
    project = db.query(Project).filter(Project.id == model.project_id).first()
    if not project or (project.owner_id != user.id and user.role != "admin"):
        raise ForbiddenError("Access denied.")
    return model


@router.get("/monitoring/{model_id}")
def get_model_monitoring(
    model_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = _get_owned_model(model_id, current_user, db)
    pred_count = db.query(func.count(Prediction.id)).filter(Prediction.model_id == model.id).scalar() or 0
    avg_latency = db.query(func.avg(Prediction.latency_ms)).filter(Prediction.model_id == model.id).scalar() or 0.0
    events = (
        db.query(MonitoringEvent)
        .filter(MonitoringEvent.model_id == model.id)
        .order_by(MonitoringEvent.created_at.desc())
        .limit(20)
        .all()
    )
    return {
        "model_id": model.id,
        "model_name": model.name,
        "is_deployed": model.is_deployed,
        "total_predictions": pred_count,
        "avg_latency_ms": round(float(avg_latency), 2),
        "events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "severity": e.severity,
                "details": e.details_json,
                "created_at": e.created_at.isoformat(),
            }
            for e in events
        ],
    }


@router.post("/monitoring/{model_id}/drift")
def check_model_drift(
    model_id: str,
    payload: DriftCheckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = _get_owned_model(model_id, current_user, db)
    exp = db.query(Experiment).filter(Experiment.id == model.experiment_id).first()
    if not exp:
        raise NotFoundError("Training experiment not found for reference data.")
    ver = db.query(DatasetVersion).filter(DatasetVersion.id == exp.version_id).first()
    if not ver:
        raise NotFoundError("Reference dataset version not found.")

    ref_df = load_dataframe(Path(ver.file_path), ".parquet")
    cur_df = pd.DataFrame(payload.current_records)
    drift_report = detect_data_drift(ref_df, cur_df)

    event = MonitoringEvent(
        model_id=model.id,
        event_type="data_drift_check",
        severity=drift_report["overall_status"],
        details_json=drift_report,
    )
    db.add(event)

    if drift_report["retraining_recommended"]:
        db.add(
            ApprovalRequest(
                project_id=model.project_id,
                user_id=current_user.id,
                request_type="retraining_proposal",
                title=f"Approve retraining for '{model.name}' due to {drift_report['drifted_count']} drifted feature(s)",
                payload_json={"model_id": model.id, "drift_status": drift_report["overall_status"]},
                status="pending",
            )
        )
    db.commit()
    record_audit_log(db, current_user.id, "monitoring.drift_check", "ml_model", model.id)
    return drift_report


@router.post("/analytics/forecast")
def forecast_dataset(
    payload: ForecastRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not dataset:
        raise NotFoundError("Dataset not found.")
    project = db.query(Project).filter(Project.id == dataset.project_id).first()
    if not project or (project.owner_id != current_user.id and user.role != "admin"):
        raise ForbiddenError("Access denied.")
    ver = db.query(DatasetVersion).filter(DatasetVersion.id == dataset.current_version_id).first()
    df = load_dataframe(Path(ver.file_path), ".parquet")
    return run_forecasting(df, payload.date_column, payload.target_column, payload.horizon)


@router.post("/analytics/anomalies")
def detect_anomalies(
    payload: AnomalyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id).first()
    if not dataset:
        raise NotFoundError("Dataset not found.")
    project = db.query(Project).filter(Project.id == dataset.project_id).first()
    if not project or (project.owner_id != current_user.id and current_user.role != "admin"):
        raise ForbiddenError("Access denied.")
    ver = db.query(DatasetVersion).filter(DatasetVersion.id == dataset.current_version_id).first()
    df = load_dataframe(Path(ver.file_path), ".parquet")
    return run_anomaly_detection(df, payload.contamination)
