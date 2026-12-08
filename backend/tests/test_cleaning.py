"""Tests for Data Cleaning Engine: bool columns, outlier clipping, standardization, preview/apply/restore."""

import io
import os
import tempfile
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient

_tmp_dir = tempfile.mkdtemp(prefix="genesis_clean_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir, 'test_clean.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(Path(_tmp_dir, "storage"))
os.environ["SECRET_KEY"] = "test-clean-secret-1234567890"

from app.data_engine.cleaning import apply_cleaning_operations  # noqa: E402
from app.database.session import Base, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


def test_cleaning_unit_bool_outliers_standardize():
    df = pd.DataFrame({
        "id": ["1", "2", "3", "4", "1"],
        "price": [100, 120, 110, 99999, 100],
        "has_5g": [True, False, True, False, True],
        "brand": [" apple ", "SAMSUNG", " Apple", None, " apple "],
    })
    cleaned, summary = apply_cleaning_operations(
        df,
        [
            {"type": "drop_duplicates"},
            {"type": "impute_missing", "params": {"strategy": "median"}},
            {"type": "clip_outliers", "params": {"iqr_factor": 1.5}},
            {"type": "standardize_categories", "params": {"case": "lower"}},
            {"type": "drop_columns", "params": {"columns": ["id"]}},
        ],
    )
    assert summary["rows_before"] == 5
    assert summary["rows_after"] == 4
    assert summary["missing_after"] == 0
    assert "id" not in cleaned.columns
    assert cleaned["price"].max() < 99999
    assert set(cleaned["brand"].tolist()) == {"apple", "samsung"}


def test_cleaning_api_preview_apply_restore():
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "clean@genesis.ai", "full_name": "Clean Tester", "password": "StrongPassword123!"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    proj = client.post("/api/v1/projects", json={"name": "Clean Project"}, headers=headers)
    pid = proj.json()["id"]

    demo_path = Path("sample_datasets/data_quality_leakage_demo.csv")
    if demo_path.exists():
        content = demo_path.read_bytes()
    else:
        buf = io.StringIO()
        pd.DataFrame({"a": [1.0, None, 999.0, 1.0], "b": [" x ", "y", "z", " x "]}).to_csv(buf, index=False)
        content = buf.getvalue().encode("utf-8")

    up = client.post(
        "/api/v1/datasets/upload",
        data={"project_id": pid, "name": "dirty_demo"},
        files={"file": ("dirty_demo.csv", content, "text/csv")},
        headers=headers,
    )
    assert up.status_code == 201
    did = up.json()["id"]
    orig_rows = up.json()["row_count"]

    # Preview
    prev = client.post(
        f"/api/v1/datasets/{did}/clean",
        json={
            "preview": True,
            "operations": [
                {"type": "drop_duplicates"},
                {"type": "impute_missing", "params": {"strategy": "median"}},
                {"type": "clip_outliers", "params": {"iqr_factor": 1.5}},
                {"type": "standardize_categories", "params": {"case": "lower"}},
            ],
        },
        headers=headers,
    )
    assert prev.status_code == 200
    assert prev.json()["preview"] is True
    assert prev.json()["summary"]["missing_after"] == 0

    # Apply creates v2
    app_res = client.post(
        f"/api/v1/datasets/{did}/clean",
        json={
            "preview": False,
            "operations": [
                {"type": "drop_duplicates"},
                {"type": "impute_missing", "params": {"strategy": "median"}},
                {"type": "clip_outliers", "params": {"iqr_factor": 1.5}},
                {"type": "standardize_categories", "params": {"case": "lower"}},
            ],
        },
        headers=headers,
    )
    assert app_res.status_code == 200
    assert app_res.json()["version_number"] == 2

    # Undo / restore v1
    vers = client.get(f"/api/v1/datasets/{did}/versions", headers=headers).json()
    v1 = next(v for v in vers if v["version_number"] == 1)
    rest = client.post(f"/api/v1/datasets/{did}/versions/{v1['id']}/restore", headers=headers)
    assert rest.status_code == 200
    assert rest.json()["version_number"] == 1

    # Confirm rows restored
    prev_after = client.get(f"/api/v1/datasets/{did}/preview", headers=headers).json()
    assert prev_after["total_rows"] == orig_rows
