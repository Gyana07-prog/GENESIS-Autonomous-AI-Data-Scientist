"""Report generation and download routes (PDF, HTML, Excel, Model Card)."""

from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, record_audit_log
from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, GenesisError, NotFoundError
from app.core.security import safe_resolve_path
from app.database.session import get_db
from app.models.entities import (
    DataProfile,
    Dataset,
    EvaluationMetric,
    Experiment,
    MLModel,
    Project,
    Report,
    User,
)
from app.reporting.generator import (
    generate_excel_report,
    generate_html_report,
    generate_pdf_report,
)

router = APIRouter(prefix="/reports", tags=["Reports"])


class GenerateReportRequest(BaseModel):
    project_id: str
    report_type: str = Field(default="executive_summary")
    format: str = Field(default="html", pattern="^(html|pdf|xlsx)$")
    title: Optional[str] = None


def _verify_project(project_id: str, user: User, db: Session) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise NotFoundError("Project not found.")
    if project.owner_id != user.id and user.role != "admin":
        raise ForbiddenError("Access denied.")
    return project


@router.post("/generate", status_code=status.HTTP_201_CREATED)
def generate_report(
    payload: GenerateReportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _verify_project(payload.project_id, current_user, db)
    datasets = db.query(Dataset).filter(Dataset.project_id == project.id).all()
    experiments = db.query(Experiment).filter(Experiment.project_id == project.id).all()
    models = db.query(MLModel).filter(MLModel.project_id == project.id).all()

    title = payload.title or f"GENESIS Report — {project.name} ({payload.report_type})"
    sections: List[Dict[str, Any]] = [
        {
            "heading": "Project Overview",
            "text": f"Project '{project.name}' contains {len(datasets)} dataset(s), {len(experiments)} experiment(s), and {len(models)} trained model(s).",
        }
    ]

    dataset_rows = []
    for ds in datasets:
        prof = (
            db.query(DataProfile)
            .filter(DataProfile.dataset_id == ds.id)
            .order_by(DataProfile.created_at.desc())
            .first()
        )
        dataset_rows.append({
            "name": ds.name,
            "rows": ds.row_count,
            "columns": ds.column_count,
            "quality_score": prof.quality_score if prof else None,
        })
    if dataset_rows:
        sections.append({"heading": "Datasets & Quality Scores", "data": dataset_rows})

    model_rows = []
    for m in models:
        metric = db.query(EvaluationMetric).filter(EvaluationMetric.model_id == m.id).first()
        model_rows.append({
            "name": m.name,
            "algorithm": m.algorithm,
            "task_type": m.task_type,
            "is_baseline": m.is_baseline,
            "is_deployed": m.is_deployed,
            "metrics": metric.metrics_json if metric else {},
        })
    if model_rows:
        sections.append({"heading": "Trained Models & Evaluation Metrics", "data": model_rows})

    if experiments:
        latest_exp = experiments[-1]
        sections.append({
            "heading": "Verification & Governance",
            "text": f"Latest experiment '{latest_exp.name}' verification status: {latest_exp.verification_json.get('verification_status', 'N/A')}.",
            "data": latest_exp.verification_json,
        })

    settings = get_settings()
    report_row = Report(
        project_id=project.id,
        report_type=payload.report_type,
        format=payload.format,
        title=title,
        file_path="",
        metadata_json={"datasets": len(datasets), "models": len(models)},
    )
    db.add(report_row)
    db.flush()

    out_path = safe_resolve_path(settings.storage_path / "reports", f"{report_row.id}.{payload.format}")
    if payload.format == "html":
        generate_html_report(title, sections, out_path)
    elif payload.format == "pdf":
        generate_pdf_report(title, sections, out_path)
    elif payload.format == "xlsx":
        generate_excel_report(title, {"Datasets": dataset_rows, "Models": model_rows}, out_path)
    else:
        raise GenesisError("Unsupported report format.")

    report_row.file_path = str(out_path)
    db.commit()
    db.refresh(report_row)

    record_audit_log(db, current_user.id, "report.generate", "report", report_row.id)
    return {
        "id": report_row.id,
        "title": report_row.title,
        "format": report_row.format,
        "report_type": report_row.report_type,
        "created_at": report_row.created_at.isoformat(),
    }


@router.get("/project/{project_id}")
def list_project_reports(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project(project_id, current_user, db)
    reports = db.query(Report).filter(Report.project_id == project_id).order_by(Report.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "report_type": r.report_type,
            "format": r.format,
            "created_at": r.created_at.isoformat(),
        }
        for r in reports
    ]


@router.get("/{report_id}/download")
def download_report(
    report_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise NotFoundError("Report not found.")
    _verify_project(report.project_id, current_user, db)
    path = Path(report.file_path)
    if not path.exists():
        raise NotFoundError("Report file not found on disk.")
    return FileResponse(path=str(path), filename=f"genesis_report_{report.id}.{report.format}")
