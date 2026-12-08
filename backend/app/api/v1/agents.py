"""AI Agents Control Center, Approvals, and GENESIS Natural Language Chat endpoints."""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.orchestrator import run_genesis_workflow
from app.api.deps import get_current_user, record_audit_log
from app.core.config import get_settings
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.security import safe_resolve_path
from app.data_engine.eda import run_eda
from app.data_engine.loaders import load_dataframe
from app.data_engine.profiling import profile_dataframe
from app.database.session import get_db
from app.llm.providers import LLMProvider
from app.models.entities import (
    AgentExecution,
    ApprovalRequest,
    Conversation,
    Dataset,
    DatasetVersion,
    Experiment,
    Message,
    MLModel,
    EvaluationMetric,
    Project,
    User,
)

router = APIRouter(tags=["Agents & Chat"])

AGENT_CATALOG = [
    {"id": "01", "name": "Master Orchestrator", "role": "Plans workflows, routes agents, manages retries & approvals"},
    {"id": "02", "name": "Data Ingestion Agent", "role": "Validates & versions CSV, XLSX, JSON, Parquet, read-only SQL"},
    {"id": "03", "name": "Data Understanding Agent", "role": "Detects schema, identifiers, target candidates & quality score"},
    {"id": "04", "name": "Data Cleaning Agent", "role": "Proposes & applies non-destructive missing/duplicate/outlier fixes"},
    {"id": "05", "name": "EDA Agent", "role": "Computes descriptive stats, correlations & Plotly chart specs"},
    {"id": "06", "name": "Feature Engineering Agent", "role": "Builds leakage-free encoding, scaling & selection pipelines"},
    {"id": "07", "name": "Machine Learning Agent", "role": "Trains classification, regression & clustering models"},
    {"id": "08", "name": "AutoML Agent", "role": "Runs bounded Optuna hyperparameter tuning & CV comparison"},
    {"id": "09", "name": "Verification Agent", "role": "Checks data leakage, split overlap, imbalance & overfitting"},
    {"id": "10", "name": "Explainable AI Agent", "role": "Computes SHAP / permutation feature attributions"},
    {"id": "11", "name": "Business Intelligence Agent", "role": "Translates verified results into facts, risks & actions"},
    {"id": "12", "name": "Reporting Agent", "role": "Exports PDF, HTML, Excel reports & Model Cards"},
    {"id": "13", "name": "Model Monitoring Agent", "role": "Detects input/prediction drift & proposes retraining"},
]


class RunAgentsRequest(BaseModel):
    project_id: str
    dataset_id: str
    objective: str = Field(default="Analyze dataset, train and verify models, and summarize business insights.")
    target_column: Optional[str] = None
    require_approval: bool = False


class ChatRequest(BaseModel):
    project_id: str
    dataset_id: Optional[str] = None
    conversation_id: Optional[str] = None
    message: str = Field(min_length=1, max_length=2000)


class ApprovalDecisionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    note: Optional[str] = None


def _verify_project(project_id: str, user: User, db: Session) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise NotFoundError("Project not found.")
    if project.owner_id != user.id and user.role != "admin":
        raise ForbiddenError("Access denied.")
    return project


@router.get("/agents/catalog")
def get_agent_catalog():
    return {"agents": AGENT_CATALOG}


@router.get("/agents/executions/{project_id}")
def list_agent_executions(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project(project_id, current_user, db)
    rows = (
        db.query(AgentExecution)
        .filter(AgentExecution.project_id == project_id)
        .order_by(AgentExecution.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "agent_name": r.agent_name,
            "stage": r.stage,
            "status": r.status,
            "output": r.output_json,
            "error_message": r.error_message,
            "duration_ms": r.duration_ms,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@router.post("/agents/run")
def run_agents(
    payload: RunAgentsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project(payload.project_id, current_user, db)
    dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.project_id == payload.project_id).first()
    if not dataset:
        raise NotFoundError("Dataset not found.")
    version = db.query(DatasetVersion).filter(DatasetVersion.id == dataset.current_version_id).first()
    if not version:
        raise NotFoundError("Dataset version not found.")

    settings = get_settings()
    artifact_dir = safe_resolve_path(settings.storage_path / "trained_models", f"agent_{dataset.id}")
    result = run_genesis_workflow(
        db=db,
        project_id=payload.project_id,
        dataset=dataset,
        version=version,
        objective=payload.objective,
        target_column=payload.target_column,
        require_approval=payload.require_approval,
        artifact_dir=artifact_dir,
    )
    record_audit_log(db, current_user.id, "agents.run", "dataset", dataset.id)
    return result


@router.get("/agents/approvals/{project_id}")
def list_approvals(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project(project_id, current_user, db)
    reqs = (
        db.query(ApprovalRequest)
        .filter(ApprovalRequest.project_id == project_id)
        .order_by(ApprovalRequest.created_at.desc())
        .all()
    )
    return [
        {
            "id": a.id,
            "request_type": a.request_type,
            "title": a.title,
            "payload": a.payload_json,
            "status": a.status,
            "decision_note": a.decision_note,
            "created_at": a.created_at.isoformat(),
        }
        for a in reqs
    ]


@router.post("/agents/approvals/{approval_id}/decide")
def decide_approval(
    approval_id: str,
    payload: ApprovalDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not req:
        raise NotFoundError("Approval request not found.")
    _verify_project(req.project_id, current_user, db)
    req.status = payload.decision
    req.decision_note = payload.note
    req.decided_at = datetime.now(timezone.utc)
    db.commit()
    return {"id": req.id, "status": req.status}


@router.post("/chat")
def genesis_chat(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Natural Language Data Analysis routed to allowlisted deterministic analytical tools."""
    _verify_project(payload.project_id, current_user, db)

    if payload.conversation_id:
        conv = db.query(Conversation).filter(Conversation.id == payload.conversation_id).first()
        if not conv:
            raise NotFoundError("Conversation not found.")
    else:
        conv = Conversation(project_id=payload.project_id, user_id=current_user.id, title=payload.message[:60])
        db.add(conv)
        db.flush()

    db.add(Message(conversation_id=conv.id, role="user", content=payload.message))

    # Resolve dataset context
    dataset = None
    if payload.dataset_id:
        dataset = db.query(Dataset).filter(Dataset.id == payload.dataset_id, Dataset.project_id == payload.project_id).first()
    if not dataset:
        dataset = db.query(Dataset).filter(Dataset.project_id == payload.project_id).order_by(Dataset.created_at.desc()).first()

    q = payload.message.lower()
    evidence: Dict[str, Any] = {"tools_executed": []}
    answer_parts: List[str] = []

    if not dataset:
        answer_parts.append("No dataset is uploaded in this project yet. Upload a CSV, Excel, JSON, or Parquet file to begin analysis.")
    else:
        ver = db.query(DatasetVersion).filter(DatasetVersion.id == dataset.current_version_id).first()
        df = load_dataframe(Path(ver.file_path), ".parquet")
        prof = profile_dataframe(df)
        evidence["dataset_id"] = dataset.id
        evidence["version_number"] = ver.version_number

        if any(kw in q for kw in ("missing", "null", "nan", "quality", "clean", "duplicate")):
            evidence["tools_executed"].append("data_profiler")
            missing_cols = [c for c in prof["columns"] if c["missing_count"] > 0]
            if missing_cols:
                col_list = ", ".join(f"{c['name']} ({c['missing_count']} / {c['missing_pct']}%)" for c in missing_cols)
                answer_parts.append(f"Columns with missing values in '{dataset.name}': {col_list}.")
            else:
                answer_parts.append(f"No missing values detected in '{dataset.name}' (v{ver.version_number}).")
            answer_parts.append(
                f"Overall data quality score: {prof['quality_score']}/100 with {prof['duplicate_rows']} duplicate row(s)."
            )

        elif any(kw in q for kw in ("model", "compare", "accuracy", "f1", "r2", "explain", "shap", "importance")):
            evidence["tools_executed"].append("experiment_inspector")
            exp = (
                db.query(Experiment)
                .filter(Experiment.project_id == payload.project_id)
                .order_by(Experiment.created_at.desc())
                .first()
            )
            if not exp:
                answer_parts.append(f"No trained models found yet for '{dataset.name}'. Start an experiment in ML Laboratory.")
            else:
                models = db.query(MLModel).filter(MLModel.experiment_id == exp.id).all()
                lines = []
                for m in models:
                    metric_row = db.query(EvaluationMetric).filter(EvaluationMetric.model_id == m.id).first()
                    if metric_row:
                        score = metric_row.metrics_json.get(exp.primary_metric)
                        lines.append(f"{m.algorithm}: {exp.primary_metric}={score}")
                answer_parts.append(f"Latest experiment '{exp.name}' ({exp.task_type}): " + "; ".join(lines) + ".")
                ver_status = exp.verification_json.get("verification_status", "unknown")
                answer_parts.append(f"Verification status: {ver_status}.")
                evidence["experiment_id"] = exp.id

        else:
            evidence["tools_executed"].extend(["data_profiler", "eda_analyzer"])
            eda = run_eda(df)
            answer_parts.append(
                f"Dataset '{dataset.name}' has {prof['row_count']} rows and {prof['column_count']} columns "
                f"(quality score {prof['quality_score']}/100)."
            )
            if eda["top_correlations"]:
                top_c = eda["top_correlations"][0]
                answer_parts.append(
                    f"Strongest numeric correlation: '{top_c['col_a']}' & '{top_c['col_b']}' (r={top_c['correlation']})."
                )
            if prof["target_candidates"]:
                tc = prof["target_candidates"][0]
                answer_parts.append(f"Top suggested target: '{tc['column']}' ({tc['task_type']}).")

    reply_text = " ".join(answer_parts)
    llm = LLMProvider()
    if llm.is_available() and dataset:
        polished = llm.generate(
            "You are GENESIS AI. Rephrase only the provided analytical facts clearly without inventing any numbers.",
            f"User question: {payload.message}\nComputed facts: {reply_text}",
        )
        if polished:
            reply_text = polished

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=reply_text,
        evidence_json=evidence,
    )
    db.add(assistant_msg)
    db.commit()

    return {
        "conversation_id": conv.id,
        "reply": reply_text,
        "evidence": evidence,
    }


@router.get("/chat/conversations/{project_id}")
def list_conversations(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _verify_project(project_id, current_user, db)
    convs = (
        db.query(Conversation)
        .filter(Conversation.project_id == project_id, Conversation.user_id == current_user.id)
        .order_by(Conversation.created_at.desc())
        .all()
    )
    out = []
    for c in convs:
        msgs = db.query(Message).filter(Message.conversation_id == c.id).order_by(Message.created_at.asc()).all()
        out.append({
            "id": c.id,
            "title": c.title,
            "messages": [
                {"id": m.id, "role": m.role, "content": m.content, "evidence": m.evidence_json}
                for m in msgs
            ],
        })
    return out
