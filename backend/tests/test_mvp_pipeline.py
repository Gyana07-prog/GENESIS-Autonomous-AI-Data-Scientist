"""End-to-end MVP backend tests: Ingestion -> Profile -> Clean -> EDA -> Train -> Verify -> Explain -> Predict."""

import io
import os
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

_tmp_dir = tempfile.mkdtemp(prefix="genesis_mvp_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir, 'test_mvp.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(Path(_tmp_dir, "storage"))
os.environ["SECRET_KEY"] = "test-mvp-secret-key-1234567890"

from app.database.session import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


def _make_sample_csv(include_leakage: bool = True) -> bytes:
    rng = np.random.default_rng(42)
    n = 120
    age = rng.integers(20, 70, size=n).astype(float)
    tenure = rng.integers(1, 60, size=n).astype(float)
    spend = np.round(rng.uniform(20, 200, size=n), 2)
    churn = ((tenure < 15) & (spend > 100)).astype(int)

    df = pd.DataFrame({
        "customer_id": [f"CUST_{i:04d}" for i in range(n)],
        "age": age,
        "tenure_months": tenure,
        "monthly_spend": spend,
        "plan": rng.choice(["basic", "pro", "enterprise"], size=n),
        "churn": churn,
    })
    if include_leakage:
        df["leaked_churn_signal"] = churn * 1.0 + rng.normal(0, 0.001, size=n)

    # Inject missing values & duplicate row
    df.loc[0, "age"] = np.nan
    df.loc[1, "monthly_spend"] = np.nan
    df = pd.concat([df, df.iloc[[0]]], ignore_index=True)

    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue().encode("utf-8")


def test_full_mvp_vertical_slice():
    # 1. Register & create project
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "mvp@genesis.ai", "full_name": "MVP Tester", "password": "StrongPassword123!"},
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    proj = client.post("/api/v1/projects", json={"name": "Churn MVP"}, headers=headers)
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    # 2. Upload CSV
    csv_bytes = _make_sample_csv(include_leakage=True)
    up = client.post(
        "/api/v1/datasets/upload",
        data={"project_id": project_id, "name": "telco_churn"},
        files={"file": ("telco_churn.csv", csv_bytes, "text/csv")},
        headers=headers,
    )
    assert up.status_code == 201
    dataset_id = up.json()["id"]
    assert up.json()["row_count"] == 121

    # 3. Profile & Preview
    prof = client.get(f"/api/v1/datasets/{dataset_id}/profile", headers=headers)
    assert prof.status_code == 200
    assert prof.json()["duplicate_rows"] == 1
    assert prof.json()["missing_cells"] >= 2

    prev = client.get(f"/api/v1/datasets/{dataset_id}/preview", headers=headers)
    assert prev.status_code == 200
    assert len(prev.json()["rows"]) == 50

    # 4. Clean dataset (drop duplicates + impute missing)
    clean_prev = client.post(
        f"/api/v1/datasets/{dataset_id}/clean",
        json={
            "preview": True,
            "operations": [
                {"type": "drop_duplicates"},
                {"type": "impute_missing", "params": {"strategy": "median"}},
            ],
        },
        headers=headers,
    )
    assert clean_prev.status_code == 200
    assert clean_prev.json()["summary"]["rows_after"] == 120

    clean_apply = client.post(
        f"/api/v1/datasets/{dataset_id}/clean",
        json={
            "preview": False,
            "operations": [
                {"type": "drop_duplicates"},
                {"type": "impute_missing", "params": {"strategy": "median"}},
            ],
        },
        headers=headers,
    )
    assert clean_apply.status_code == 200
    assert clean_apply.json()["version_number"] == 2

    # 5. EDA
    eda = client.post(
        f"/api/v1/datasets/{dataset_id}/analyze",
        json={"target_column": "churn"},
        headers=headers,
    )
    assert eda.status_code == 200
    assert len(eda.json()["charts"]) >= 2

    # 6. Train models (baseline + logistic_regression + random_forest + xgboost)
    train_resp = client.post(
        "/api/v1/training/start",
        json={
            "project_id": project_id,
            "dataset_id": dataset_id,
            "target_column": "churn",
            "algorithms": ["logistic_regression", "random_forest", "xgboost"],
        },
        headers=headers,
    )
    assert train_resp.status_code == 202
    job_id = train_resp.json()["job_id"]
    exp_id = train_resp.json()["experiment_id"]

    # Poll job until completed
    for _ in range(60):
        job_status = client.get(f"/api/v1/jobs/{job_id}", headers=headers).json()
        if job_status["status"] in ("completed", "failed"):
            break
        time.sleep(0.25)

    assert job_status["status"] == "completed", job_status.get("error_message")

    # 7. Inspect experiment & verification leakage flag
    exp_data = client.get(f"/api/v1/experiments/{exp_id}", headers=headers).json()
    assert exp_data["status"] == "completed"
    assert len(exp_data["models"]) == 4  # dummy_baseline + 3 candidates
    assert exp_data["verification"]["verification_status"] == "flagged"
    best_model_id = exp_data["best_model_id"]
    assert best_model_id is not None

    # 8. Explainability
    explain = client.get(f"/api/v1/models/{best_model_id}/explain", headers=headers)
    assert explain.status_code == 200
    assert len(explain.json()["explainability"]["feature_importance"]) > 0

    # 9. Deploy & Predict
    dep = client.post(f"/api/v1/models/{best_model_id}/deploy", headers=headers)
    assert dep.status_code == 200
    assert dep.json()["is_deployed"] is True

    pred = client.post(
        f"/api/v1/models/{best_model_id}/predict",
        json={
            "records": [{"age": 35, "tenure_months": 6, "monthly_spend": 150, "plan": "pro", "leaked_churn_signal": 1.0}],
            "is_simulation": True,
        },
        headers=headers,
    )
    assert pred.status_code == 200
    assert len(pred.json()["predictions"]) == 1
    assert "disclaimer" in pred.json()
