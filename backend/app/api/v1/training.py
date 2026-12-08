"""Training, AutoML experiments, Model Registry, Prediction, Explainability & What-If Simulation routes."""

import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import joblib
import pandas as pd
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_audit_log
from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, GenesisError, NotFoundError
from app.core.security import safe_resolve_path
from app.data_engine.loaders import load_dataframe
from app.database.session import SessionLocal, get_db
from app.ml_engine.preprocessing import extract_datetime_features, identify_feature_columns
from app.ml_engine.trainer import compute_file_sha256, infer_task_type, run_training_pipeline
from app.models.entities import (
    Dataset,
    DatasetVersion,
    EvaluationMetric,
    Experiment,
    MLModel,
    ModelVersion,
    Prediction,
    Project,
    User,
)
from app.workers.job_manager import create_job, submit_background_job

router = APIRouter(tags=["Training & Models"])


class TrainingStartRequest(BaseModel):
    project_id: str
    dataset_id: str
    version_id: Optional[str] = None
    name: Optional[str] = None
    target_column: Optional[str] = None
    task_type: Optional[str] = None
    algorithms: Optional[List[str]] = None
    use_automl: bool = False
    optuna_trials: int = Field(default=6, ge=2, le=30)
    test_size: float = Field(default=0.2, ge=0.1, le=0.4)
    random_seed: int = 42


class PredictRequest(BaseModel):
    records: List[Dict[str, Any]]
    is_simulation: bool = False


def _verify_project_access(project_id: str, user: User, db: Session) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise NotFoundError("Project not found.")
    if project.owner_id != user.id and user.role != "admin":
        raise ForbiddenError("Access denied.")
    return project


def _get_owned_model(model_id: str, user: User, db: Session) -> MLModel:
    model = db.query(MLModel).filter(MLModel.id == model_id).first()
    if not model:
        raise NotFoundError("Model not found.")
    _verify_project_access(model.project_id, user, db)
    return model


def _load_verified_bundle(model_version: ModelVersion) -> Dict[str, Any]:
    settings = get_settings()
    trained_dir = (settings.storage_path / "trained_models").resolve()
    artifact_path = Path(model_version.artifact_path).resolve()
    if trained_dir not in artifact_path.parents:
        raise ForbiddenError("Model artifact path is outside trusted storage.")
    if not artifact_path.exists():
        raise NotFoundError("Model artifact file missing.")
    actual_sha = compute_file_sha256(artifact_path)
    if actual_sha != model_version.artifact_sha256:
        raise GenesisError("Model artifact integrity check failed (SHA-256 mismatch).", status_code=500)
    return joblib.load(artifact_path)


def _execute_training_job(
    experiment_id: str,
    version_path: str,
    payload_dict: Dict[str, Any],
):
    def _task(_job_id: str, progress_cb):
        df = load_dataframe(Path(version_path), ".parquet")
        settings = get_settings()
        artifact_dir = safe_resolve_path(settings.storage_path / "trained_models", experiment_id)

        result = run_training_pipeline(
            df=df,
            target_column=payload_dict.get("target_column"),
            artifact_dir=artifact_dir,
            task_type=payload_dict.get("task_type"),
            algorithms=payload_dict.get("algorithms"),
            use_automl=payload_dict.get("use_automl", False),
            optuna_trials=payload_dict.get("optuna_trials", 6),
            test_size=payload_dict.get("test_size", 0.2),
            random_seed=payload_dict.get("random_seed", 42),
            progress_cb=progress_cb,
        )

        db = SessionLocal()
        try:
            exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
            if not exp:
                return {"experiment_id": experiment_id}

            best_model_id: Optional[str] = None
            for m in result["models"]:
                ml_model = MLModel(
                    project_id=exp.project_id,
                    experiment_id=exp.id,
                    name=f"{exp.name} - {m['algorithm']}",
                    algorithm=m["algorithm"],
                    task_type=result["task_type"],
                    is_baseline=m["is_baseline"],
                )
                db.add(ml_model)
                db.flush()

                ver = ModelVersion(
                    model_id=ml_model.id,
                    version_number=1,
                    artifact_path=m["artifact_path"],
                    artifact_sha256=m["artifact_sha256"],
                    feature_columns_json=m["feature_columns"],
                    hyperparameters_json=m["hyperparameters"],
                    training_metadata_json={
                        "random_seed": payload_dict.get("random_seed", 42),
                        "test_size": payload_dict.get("test_size", 0.2),
                        "target_column": payload_dict.get("target_column"),
                    },
                    stage="staging",
                )
                db.add(ver)
                db.flush()
                ml_model.active_version_id = ver.id

                db.add(
                    EvaluationMetric(
                        model_id=ml_model.id,
                        model_version_id=ver.id,
                        split_name="test",
                        metrics_json=m["test_metrics"],
                        explainability_json=m["explainability"],
                    )
                )
                if m["algorithm"] == result.get("best_algorithm"):
                    best_model_id = ml_model.id

            exp.status = "completed"
            exp.best_model_id = best_model_id
            exp.verification_json = result["verification"]
            db.commit()
        finally:
            db.close()

        return {
            "experiment_id": experiment_id,
            "best_model_id": best_model_id,
            "best_algorithm": result.get("best_algorithm"),
            "duration_ms": result.get("duration_ms"),
        }

    return _task


def _start_experiment(
    payload: TrainingStartRequest,
    current_user: User,
    db: Session,
    is_automl: bool = False,
) -> Dict[str, Any]:
    _verify_project_access(payload.project_id, current_user, db)
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.project_id == payload.project_id).first()
    if not dataset:
        raise NotFoundError("Dataset not found in this project.")

    vid = payload.version_id or dataset.current_version_id
    version = db.query(DatasetVersion).filter(DatasetVersion.id == vid, DatasetVersion.dataset_id == dataset.id).first()
    if not version:
        raise NotFoundError("Dataset version not found.")

    df_head = load_dataframe(Path(version.file_path), ".parquet")
    resolved_task = payload.task_type or infer_task_type(df_head, payload.target_column)
    primary_metric = (
        "f1" if resolved_task == "classification" else ("r2" if resolved_task == "regression" else "silhouette_score")
    )

    exp = Experiment(
        project_id=payload.project_id,
        dataset_id=dataset.id,
        version_id=version.id,
        name=(payload.name or f"{dataset.name} ({resolved_task})").strip(),
        task_type=resolved_task,
        target_column=payload.target_column,
        primary_metric=primary_metric,
        config_json=payload.model_dump() | {"use_automl": is_automl or payload.use_automl},
        status="running",
    )
    db.add(exp)
    db.flush()

    job = create_job(
        db=db,
        user_id=current_user.id,
        job_type="automl_experiment" if (is_automl or payload.use_automl) else "ml_training",
        project_id=payload.project_id,
        initial_message=f"Queued {resolved_task} training for {dataset.name}",
    )
    db.commit()

    payload_dict = payload.model_dump()
    payload_dict["use_automl"] = is_automl or payload.use_automl
    payload_dict["task_type"] = resolved_task

    submit_background_job(job.id, _execute_training_job(exp.id, version.file_path, payload_dict))
    record_audit_log(db, current_user.id, "training.start", "experiment", exp.id, {"job_id": job.id})
    return {"experiment_id": exp.id, "job_id": job.id, "task_type": resolved_task, "status": "running"}


@router.post("/training/start", status_code=status.HTTP_202_ACCEPTED)
def start_training(
    payload: TrainingStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _start_experiment(payload, current_user, db, is_automl=payload.use_automl)


@router.post("/experiments/start", status_code=status.HTTP_202_ACCEPTED)
def start_automl_experiment(
    payload: TrainingStartRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _start_experiment(payload, current_user, db, is_automl=True)


@router.get("/experiments/project/{project_id}")
def list_project_experiments(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project_access(project_id, current_user, db)
    exps = (
        db.query(Experiment)
        .filter(Experiment.project_id == project_id)
        .order_by(Experiment.created_at.desc())
        .all()
    )
    return [
        {
            "id": e.id,
            "name": e.name,
            "task_type": e.task_type,
            "target_column": e.target_column,
            "primary_metric": e.primary_metric,
            "status": e.status,
            "best_model_id": e.best_model_id,
            "verification": e.verification_json,
            "created_at": e.created_at.isoformat(),
        }
        for e in exps
    ]


@router.get("/experiments/{experiment_id}")
def get_experiment(
    experiment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    exp = db.query(Experiment).filter(Experiment.id == experiment_id).first()
    if not exp:
        raise NotFoundError("Experiment not found.")
    _verify_project_access(exp.project_id, current_user, db)

    models = db.query(MLModel).filter(MLModel.experiment_id == exp.id).all()
    model_summaries = []
    for m in models:
        metric_row = (
            db.query(EvaluationMetric)
            .filter(EvaluationMetric.model_id == m.id)
            .order_by(EvaluationMetric.created_at.desc())
            .first()
        )
        model_summaries.append({
            "id": m.id,
            "name": m.name,
            "algorithm": m.algorithm,
            "is_baseline": m.is_baseline,
            "is_deployed": m.is_deployed,
            "metrics": metric_row.metrics_json if metric_row else {},
            "explainability": metric_row.explainability_json if metric_row else {},
        })

    return {
        "id": exp.id,
        "project_id": exp.project_id,
        "dataset_id": exp.dataset_id,
        "version_id": exp.version_id,
        "name": exp.name,
        "task_type": exp.task_type,
        "target_column": exp.target_column,
        "primary_metric": exp.primary_metric,
        "status": exp.status,
        "best_model_id": exp.best_model_id,
        "verification": exp.verification_json,
        "models": model_summaries,
        "created_at": exp.created_at.isoformat(),
    }


@router.get("/models/project/{project_id}")
def list_project_models(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project_access(project_id, current_user, db)
    models = db.query(MLModel).filter(MLModel.project_id == project_id).order_by(MLModel.created_at.desc()).all()
    out = []
    for m in models:
        metric_row = db.query(EvaluationMetric).filter(EvaluationMetric.model_id == m.id).first()
        ver = db.query(ModelVersion).filter(ModelVersion.id == m.active_version_id).first()
        out.append({
            "id": m.id,
            "name": m.name,
            "algorithm": m.algorithm,
            "task_type": m.task_type,
            "is_baseline": m.is_baseline,
            "is_deployed": m.is_deployed,
            "stage": ver.stage if ver else "staging",
            "feature_columns": ver.feature_columns_json if ver else [],
            "metrics": metric_row.metrics_json if metric_row else {},
            "created_at": m.created_at.isoformat(),
        })
    return out


@router.get("/models/{model_id}/metrics")
def get_model_metrics(
    model_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = _get_owned_model(model_id, current_user, db)
    metric_row = db.query(EvaluationMetric).filter(EvaluationMetric.model_id == model.id).first()
    return {
        "model_id": model.id,
        "algorithm": model.algorithm,
        "task_type": model.task_type,
        "metrics": metric_row.metrics_json if metric_row else {},
    }


@router.get("/models/{model_id}/explain")
def get_model_explanations(
    model_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = _get_owned_model(model_id, current_user, db)
    metric_row = db.query(EvaluationMetric).filter(EvaluationMetric.model_id == model.id).first()
    return {
        "model_id": model.id,
        "algorithm": model.algorithm,
        "explainability": metric_row.explainability_json if metric_row else {},
    }


@router.post("/models/{model_id}/predict")
def predict_with_model(
    model_id: str,
    payload: PredictRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not payload.records:
        raise GenesisError("At least one input record is required.")

    model = _get_owned_model(model_id, current_user, db)
    ver = db.query(ModelVersion).filter(ModelVersion.id == model.active_version_id).first()
    if not ver:
        raise NotFoundError("Active model version not found.")

    bundle = _load_verified_bundle(ver)
    pipe = bundle["pipeline"] if isinstance(bundle, dict) else bundle
    feature_cols = bundle.get("feature_columns", ver.feature_columns_json) if isinstance(bundle, dict) else ver.feature_columns_json
    classes = bundle.get("classes") if isinstance(bundle, dict) else None

    t0 = time.perf_counter()
    input_df = pd.DataFrame(payload.records)
    for col in feature_cols:
        if col not in input_df.columns:
            input_df[col] = None
    input_df = input_df[feature_cols]

    preds = pipe.predict(input_df)
    probs = pipe.predict_proba(input_df).tolist() if hasattr(pipe, "predict_proba") else None

    results = []
    for idx, pred_val in enumerate(preds):
        decoded = classes[int(pred_val)] if classes and int(pred_val) < len(classes) else (pred_val.item() if hasattr(pred_val, "item") else pred_val)
        item: Dict[str, Any] = {"prediction": decoded}
        if probs is not None:
            item["probabilities"] = {
                str(classes[i] if classes else i): round(float(p), 4)
                for i, p in enumerate(probs[idx])
            }
        results.append(item)

    latency_ms = round((time.perf_counter() - t0) * 1000, 2)
    db.add(
        Prediction(
            model_id=model.id,
            model_version_id=ver.id,
            input_json={"records": payload.records[:5]},
            output_json={"predictions": results[:5]},
            latency_ms=latency_ms,
            is_simulation=payload.is_simulation,
        )
    )
    db.commit()

    response: Dict[str, Any] = {
        "model_id": model.id,
        "model_version_id": ver.id,
        "predictions": results,
        "latency_ms": latency_ms,
        "is_simulation": payload.is_simulation,
    }
    if payload.is_simulation:
        response["disclaimer"] = "What-If simulation outputs are hypothetical model estimates, not guaranteed future outcomes or causal conclusions."
    return response


@router.post("/models/{model_id}/deploy")
def deploy_model(
    model_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    model = _get_owned_model(model_id, current_user, db)
    ver = db.query(ModelVersion).filter(ModelVersion.id == model.active_version_id).first()
    if not ver:
        raise NotFoundError("Active model version not found.")

    model.is_deployed = True
    ver.stage = "production"
    db.commit()
    record_audit_log(db, current_user.id, "model.deploy", "ml_model", model.id)
    return {"model_id": model.id, "is_deployed": True, "stage": "production"}
