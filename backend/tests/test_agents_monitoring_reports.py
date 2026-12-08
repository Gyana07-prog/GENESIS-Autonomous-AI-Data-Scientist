"""Tests for Agents, Analyst-Reviewer Debate, Chat, Forecasting, Anomaly Detection, Drift & Reports."""

import io
import os
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

_tmp_dir = tempfile.mkdtemp(prefix="genesis_full_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir, 'test_full.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(Path(_tmp_dir, "storage"))
os.environ["SECRET_KEY"] = "test-full-secret-key-1234567890"
os.environ["LLM_PROVIDER"] = "none"

from app.database.session import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


def _setup_user_project():
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "full@genesis.ai", "full_name": "Full Tester", "password": "StrongPassword123!"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post("/api/v1/projects", json={"name": "Full Suite"}, headers=headers)
    return headers, proj.json()["id"]


def test_agents_chat_analytics_monitoring_reports():
    headers, project_id = _setup_user_project()

    # Upload regression + time series dataset
    rng = np.random.default_rng(7)
    n = 60
    dates = pd.date_range("2025-01-01", periods=n, freq="D")
    df = pd.DataFrame({
        "date": dates.astype(str),
        "marketing_spend": np.round(rng.uniform(100, 500, n), 2),
        "price": np.round(rng.uniform(10, 50, n), 2),
        "sales": np.round(200 + np.arange(n) * 3.0 + rng.normal(0, 10, n), 2),
    })
    df.loc[5, "marketing_spend"] = np.nan
    buf = io.StringIO()
    df.to_csv(buf, index=False)

    up = client.post(
        "/api/v1/datasets/upload",
        data={"project_id": project_id, "name": "retail_sales"},
        files={"file": ("retail_sales.csv", buf.getvalue().encode("utf-8"), "text/csv")},
        headers=headers,
    )
    assert up.status_code == 201
    dataset_id = up.json()["id"]

    # 1. Agent catalog & LangGraph run
    cat = client.get("/api/v1/agents/catalog", headers=headers)
    assert len(cat.json()["agents"]) == 13

    agent_res = client.post(
        "/api/v1/agents/run",
        json={"project_id": project_id, "dataset_id": dataset_id, "target_column": "sales", "require_approval": True},
        headers=headers,
    )
    assert agent_res.status_code == 200
    data = agent_res.json()
    assert data["debate"]["proposed_count"] >= 1
    assert len(data["agent_logs"]) >= 4

    # Check approval request created
    approvals = client.get(f"/api/v1/agents/approvals/{project_id}", headers=headers).json()
    assert len(approvals) >= 1
    dec = client.post(
        f"/api/v1/agents/approvals/{approvals[0]['id']}/decide",
        json={"decision": "approved", "note": "Looks good"},
        headers=headers,
    )
    assert dec.status_code == 200
    assert dec.json()["status"] == "approved"

    # 2. Natural Language Chat
    chat1 = client.post(
        "/api/v1/chat",
        json={"project_id": project_id, "dataset_id": dataset_id, "message": "Which columns contain missing values?"},
        headers=headers,
    )
    assert chat1.status_code == 200
    assert "marketing_spend" in chat1.json()["reply"]

    # 3. Forecasting & Anomalies
    fc = client.post(
        "/api/v1/analytics/forecast",
        json={"dataset_id": dataset_id, "date_column": "date", "target_column": "sales", "horizon": 7},
        headers=headers,
    )
    assert fc.status_code == 200
    assert len(fc.json()["forecast"]) == 7

    anom = client.post(
        "/api/v1/analytics/anomalies",
        json={"dataset_id": dataset_id, "contamination": 0.05},
        headers=headers,
    )
    assert anom.status_code == 200
    assert anom.json()["anomaly_count"] >= 1

    # 4. Train regression model + Drift Monitoring
    tr = client.post(
        "/api/v1/training/start",
        json={"project_id": project_id, "dataset_id": dataset_id, "target_column": "sales", "algorithms": ["ridge", "random_forest"]},
        headers=headers,
    )
    job_id = tr.json()["job_id"]
    exp_id = tr.json()["experiment_id"]
    for _ in range(40):
        js = client.get(f"/api/v1/jobs/{job_id}", headers=headers).json()
        if js["status"] in ("completed", "failed"):
            break
        time.sleep(0.2)
    assert js["status"] == "completed"

    exp = client.get(f"/api/v1/experiments/{exp_id}", headers=headers).json()
    model_id = exp["best_model_id"]

    # Send shifted data to trigger drift detection
    shifted_records = [{"marketing_spend": 9000.0, "price": 500.0} for _ in range(20)]
    drift = client.post(f"/api/v1/monitoring/{model_id}/drift", json={"current_records": shifted_records}, headers=headers)
    assert drift.status_code == 200
    assert drift.json()["drifted_count"] >= 1
    assert drift.json()["retraining_recommended"] is True

    mon = client.get(f"/api/v1/monitoring/{model_id}", headers=headers)
    assert mon.status_code == 200
    assert len(mon.json()["events"]) >= 1

    # 5. Reports (HTML, PDF, XLSX)
    for fmt in ("html", "pdf", "xlsx"):
        rep = client.post(
            "/api/v1/reports/generate",
            json={"project_id": project_id, "report_type": "executive_summary", "format": fmt},
            headers=headers,
        )
        assert rep.status_code == 201
        dl = client.get(f"/api/v1/reports/{rep.json()['id']}/download", headers=headers)
        assert dl.status_code == 200
        assert len(dl.content) > 100


def test_security_edge_cases():
    headers, project_id = _setup_user_project() if False else (None, None)
    login = client.post("/api/v1/auth/login", json={"email": "full@genesis.ai", "password": "StrongPassword123!"})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    projs = client.get("/api/v1/projects", headers=headers).json()
    project_id = projs[0]["id"]

    # Invalid file extension
    bad_up = client.post(
        "/api/v1/datasets/upload",
        data={"project_id": project_id},
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        headers=headers,
    )
    assert bad_up.status_code == 400

    # Forbidden SQL mutation
    bad_sql = client.post(
        "/api/v1/datasets/import-sql",
        json={"project_id": project_id, "name": "hack", "connection_url": "sqlite:///./genesis.db", "query": "DROP TABLE users"},
        headers=headers,
    )
    assert bad_sql.status_code == 400
