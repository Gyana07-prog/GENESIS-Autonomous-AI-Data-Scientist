"""Dataset ingestion, versioning (Data Time Machine), profiling, cleaning, and EDA routes."""

import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_audit_log
from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, GenesisError, NotFoundError
from app.core.security import safe_resolve_path, sanitize_filename
from app.data_engine.cleaning import apply_cleaning_operations
from app.data_engine.eda import run_eda
from app.data_engine.loaders import (
    ALLOWED_EXTENSIONS,
    load_dataframe,
    load_from_readonly_sql,
    save_versioned_parquet,
)
from app.data_engine.profiling import profile_dataframe
from app.database.session import get_db
from app.models.entities import (
    AnalysisRun,
    DataProfile,
    Dataset,
    DatasetVersion,
    Project,
    Transformation,
    User,
)

router = APIRouter(prefix="/datasets", tags=["Datasets"])


class SQLImportRequest(BaseModel):
    project_id: str
    name: str = Field(min_length=2, max_length=160)
    connection_url: str
    query: str


class CleaningOperation(BaseModel):
    type: str
    params: Dict[str, Any] = Field(default_factory=dict)


class CleanDatasetRequest(BaseModel):
    operations: List[CleaningOperation]
    preview: bool = False
    description: Optional[str] = None


class AnalyzeRequest(BaseModel):
    target_column: Optional[str] = None
    version_id: Optional[str] = None


def _get_owned_dataset(dataset_id: str, user: User, db: Session) -> Dataset:
    dataset = db.query(Dataset).filter(Dataset.id == dataset_id).first()
    if not dataset:
        raise NotFoundError("Dataset not found.")
    project = db.query(Project).filter(Project.id == dataset.project_id).first()
    if not project or (project.owner_id != user.id and user.role != "admin"):
        raise ForbiddenError("You do not have access to this dataset.")
    return dataset


def _get_version(dataset: Dataset, version_id: Optional[str], db: Session) -> DatasetVersion:
    vid = version_id or dataset.current_version_id
    version = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id, DatasetVersion.id == vid)
        .first()
    )
    if not version:
        raise NotFoundError("Dataset version not found.")
    return version


@router.get("/project/{project_id}")
def list_project_datasets(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise NotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != "admin":
        raise ForbiddenError("Access denied.")
    datasets = (
        db.query(Dataset)
        .filter(Dataset.project_id == project_id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    return [
        {
            "id": d.id,
            "project_id": d.project_id,
            "name": d.name,
            "original_filename": d.original_filename,
            "file_format": d.file_format,
            "file_size_bytes": d.file_size_bytes,
            "row_count": d.row_count,
            "column_count": d.column_count,
            "current_version_id": d.current_version_id,
            "created_at": d.created_at.isoformat(),
        }
        for d in datasets
    ]


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    project_id: str = Form(...),
    name: Optional[str] = Form(default=None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise NotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != "admin":
        raise ForbiddenError("Access denied.")

    settings = get_settings()
    safe_name = sanitize_filename(file.filename or "dataset.csv")
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise GenesisError(f"Unsupported file extension '{ext}'.")

    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) == 0:
        raise GenesisError("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise GenesisError(f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB.")

    dataset = Dataset(
        project_id=project.id,
        name=(name or Path(safe_name).stem).strip(),
        original_filename=safe_name,
        file_format=ext.lstrip("."),
        file_size_bytes=len(content),
        raw_file_path="",
    )
    db.add(dataset)
    db.flush()

    raw_dir = safe_resolve_path(settings.storage_path / "raw", dataset.id)
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_path = safe_resolve_path(raw_dir, safe_name)
    raw_path.write_bytes(content)

    try:
        df = load_dataframe(raw_path, ext)
    except Exception as exc:
        shutil.rmtree(raw_dir, ignore_errors=True)
        db.rollback()
        raise GenesisError(f"Failed to parse uploaded dataset: {exc}")

    if df.empty or df.shape[1] == 0:
        shutil.rmtree(raw_dir, ignore_errors=True)
        db.rollback()
        raise GenesisError("Dataset contains no rows or columns.")

    dataset.raw_file_path = str(raw_path)
    dataset.row_count = int(df.shape[0])
    dataset.column_count = int(df.shape[1])

    proc_dir = safe_resolve_path(settings.storage_path / "processed", dataset.id)
    v1_path = safe_resolve_path(proc_dir, "v1.parquet")
    save_versioned_parquet(df, v1_path)

    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        file_path=str(v1_path),
        row_count=int(df.shape[0]),
        column_count=int(df.shape[1]),
        schema_json={str(c): str(dt) for c, dt in df.dtypes.items()},
        description="Initial raw ingestion",
        is_raw=True,
    )
    db.add(version)
    db.flush()
    dataset.current_version_id = version.id

    profile = profile_dataframe(df)
    profile_row = DataProfile(
        dataset_id=dataset.id,
        version_id=version.id,
        quality_score=profile["quality_score"],
        quality_breakdown_json=profile["quality_breakdown"],
        profile_json=profile,
        target_candidates_json=profile["target_candidates"],
    )
    db.add(profile_row)
    db.commit()

    record_audit_log(db, current_user.id, "dataset.upload", "dataset", dataset.id, {"filename": safe_name})
    return {
        "id": dataset.id,
        "name": dataset.name,
        "row_count": dataset.row_count,
        "column_count": dataset.column_count,
        "current_version_id": version.id,
        "quality_score": profile["quality_score"],
    }


@router.post("/import-sql", status_code=status.HTTP_201_CREATED)
def import_from_sql(
    payload: SQLImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == payload.project_id).first()
    if not project:
        raise NotFoundError("Project not found.")
    if project.owner_id != current_user.id and current_user.role != "admin":
        raise ForbiddenError("Access denied.")

    df = load_from_readonly_sql(payload.connection_url, payload.query)
    if df.empty:
        raise GenesisError("SQL query returned 0 rows.")

    settings = get_settings()
    dataset = Dataset(
        project_id=project.id,
        name=payload.name.strip(),
        original_filename="sql_import.parquet",
        file_format="parquet",
        file_size_bytes=0,
        row_count=int(df.shape[0]),
        column_count=int(df.shape[1]),
        raw_file_path="",
    )
    db.add(dataset)
    db.flush()

    raw_dir = safe_resolve_path(settings.storage_path / "raw", dataset.id)
    raw_path = safe_resolve_path(raw_dir, "sql_import.parquet")
    save_versioned_parquet(df, raw_path)
    dataset.raw_file_path = str(raw_path)
    dataset.file_size_bytes = raw_path.stat().st_size

    proc_dir = safe_resolve_path(settings.storage_path / "processed", dataset.id)
    v1_path = safe_resolve_path(proc_dir, "v1.parquet")
    save_versioned_parquet(df, v1_path)

    version = DatasetVersion(
        dataset_id=dataset.id,
        version_number=1,
        file_path=str(v1_path),
        row_count=int(df.shape[0]),
        column_count=int(df.shape[1]),
        schema_json={str(c): str(dt) for c, dt in df.dtypes.items()},
        description="Read-only SQL import",
        is_raw=True,
    )
    db.add(version)
    db.flush()
    dataset.current_version_id = version.id

    profile = profile_dataframe(df)
    db.add(
        DataProfile(
            dataset_id=dataset.id,
            version_id=version.id,
            quality_score=profile["quality_score"],
            quality_breakdown_json=profile["quality_breakdown"],
            profile_json=profile,
            target_candidates_json=profile["target_candidates"],
        )
    )
    db.commit()
    return {"id": dataset.id, "name": dataset.name, "row_count": dataset.row_count, "column_count": dataset.column_count}


@router.get("/{dataset_id}/preview")
def preview_dataset(
    dataset_id: str,
    limit: int = 50,
    version_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _get_owned_dataset(dataset_id, current_user, db)
    version = _get_version(dataset, version_id, db)
    df = load_dataframe(Path(version.file_path), ".parquet")
    head_df = df.head(min(max(limit, 1), 200))
    rows = head_df.astype(object).where(head_df.notna(), None).to_dict(orient="records")
    return {
        "dataset_id": dataset.id,
        "version_id": version.id,
        "version_number": version.version_number,
        "columns": [str(c) for c in df.columns],
        "total_rows": int(df.shape[0]),
        "rows": rows,
    }


@router.get("/{dataset_id}/profile")
def get_dataset_profile(
    dataset_id: str,
    version_id: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _get_owned_dataset(dataset_id, current_user, db)
    version = _get_version(dataset, version_id, db)
    profile_row = (
        db.query(DataProfile)
        .filter(DataProfile.dataset_id == dataset.id, DataProfile.version_id == version.id)
        .first()
    )
    if not profile_row:
        df = load_dataframe(Path(version.file_path), ".parquet")
        profile = profile_dataframe(df)
        profile_row = DataProfile(
            dataset_id=dataset.id,
            version_id=version.id,
            quality_score=profile["quality_score"],
            quality_breakdown_json=profile["quality_breakdown"],
            profile_json=profile,
            target_candidates_json=profile["target_candidates"],
        )
        db.add(profile_row)
        db.commit()
    return profile_row.profile_json


@router.post("/{dataset_id}/clean")
def clean_dataset(
    dataset_id: str,
    payload: CleanDatasetRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _get_owned_dataset(dataset_id, current_user, db)
    current_ver = _get_version(dataset, None, db)
    df = load_dataframe(Path(current_ver.file_path), ".parquet")

    ops = [op.model_dump() for op in payload.operations]
    cleaned_df, summary = apply_cleaning_operations(df, ops)

    if payload.preview:
        head_clean = cleaned_df.head(20)
        preview_rows = head_clean.astype(object).where(head_clean.notna(), None).to_dict(orient="records")
        return {
            "preview": True,
            "summary": summary,
            "columns": [str(c) for c in cleaned_df.columns],
            "sample_rows": preview_rows,
        }

    settings = get_settings()
    next_ver_num = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id)
        .count()
        + 1
    )
    proc_dir = safe_resolve_path(settings.storage_path / "processed", dataset.id)
    new_path = safe_resolve_path(proc_dir, f"v{next_ver_num}.parquet")
    save_versioned_parquet(cleaned_df, new_path)

    new_ver = DatasetVersion(
        dataset_id=dataset.id,
        version_number=next_ver_num,
        parent_version_id=current_ver.id,
        file_path=str(new_path),
        row_count=int(cleaned_df.shape[0]),
        column_count=int(cleaned_df.shape[1]),
        schema_json={str(c): str(dt) for c, dt in cleaned_df.dtypes.items()},
        description=payload.description or f"Cleaning ({len(ops)} operations)",
        is_raw=False,
    )
    db.add(new_ver)
    db.flush()

    trans = Transformation(
        dataset_id=dataset.id,
        source_version_id=current_ver.id,
        target_version_id=new_ver.id,
        operation_type="batch_cleaning",
        params_json={"operations": ops},
        preview_summary_json=summary,
        status="applied",
    )
    db.add(trans)

    dataset.current_version_id = new_ver.id
    dataset.row_count = int(cleaned_df.shape[0])
    dataset.column_count = int(cleaned_df.shape[1])

    profile = profile_dataframe(cleaned_df)
    db.add(
        DataProfile(
            dataset_id=dataset.id,
            version_id=new_ver.id,
            quality_score=profile["quality_score"],
            quality_breakdown_json=profile["quality_breakdown"],
            profile_json=profile,
            target_candidates_json=profile["target_candidates"],
        )
    )
    db.commit()

    record_audit_log(db, current_user.id, "dataset.clean", "dataset", dataset.id, {"version": next_ver_num})
    return {
        "preview": False,
        "version_id": new_ver.id,
        "version_number": new_ver.version_number,
        "summary": summary,
        "quality_score": profile["quality_score"],
    }


@router.get("/{dataset_id}/versions")
def list_versions(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _get_owned_dataset(dataset_id, current_user, db)
    versions = (
        db.query(DatasetVersion)
        .filter(DatasetVersion.dataset_id == dataset.id)
        .order_by(DatasetVersion.version_number.desc())
        .all()
    )
    return [
        {
            "id": v.id,
            "version_number": v.version_number,
            "parent_version_id": v.parent_version_id,
            "row_count": v.row_count,
            "column_count": v.column_count,
            "description": v.description,
            "is_raw": v.is_raw,
            "is_current": v.id == dataset.current_version_id,
            "created_at": v.created_at.isoformat(),
        }
        for v in versions
    ]


@router.post("/{dataset_id}/versions/{version_id}/restore")
def restore_version(
    dataset_id: str,
    version_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _get_owned_dataset(dataset_id, current_user, db)
    target_ver = _get_version(dataset, version_id, db)
    dataset.current_version_id = target_ver.id
    dataset.row_count = target_ver.row_count
    dataset.column_count = target_ver.column_count
    db.commit()
    record_audit_log(db, current_user.id, "dataset.restore_version", "dataset", dataset.id, {"version_id": version_id})
    return {"dataset_id": dataset.id, "current_version_id": target_ver.id, "version_number": target_ver.version_number}


@router.post("/{dataset_id}/analyze")
def analyze_dataset(
    dataset_id: str,
    payload: AnalyzeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dataset = _get_owned_dataset(dataset_id, current_user, db)
    version = _get_version(dataset, payload.version_id, db)
    df = load_dataframe(Path(version.file_path), ".parquet")

    eda_result = run_eda(df, target_column=payload.target_column)
    run = AnalysisRun(
        project_id=dataset.project_id,
        dataset_id=dataset.id,
        version_id=version.id,
        analysis_type="eda",
        results_json=eda_result,
        charts_json=eda_result.get("charts", []),
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    record_audit_log(db, current_user.id, "dataset.analyze", "analysis_run", run.id)
    return {"analysis_id": run.id, "version_id": version.id, **eda_result}
