"""Phase 02 tests: Health, Authentication, Authorization, and Project CRUD."""

import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Isolate test DB and storage before importing app
_tmp_dir = tempfile.mkdtemp(prefix="genesis_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_tmp_dir, 'test_genesis.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(Path(_tmp_dir, "storage"))
os.environ["SECRET_KEY"] = "test-secret-key-for-pytest-only-123456"

from app.main import app  # noqa: E402
from app.database.session import Base, engine  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


def test_health_check():
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["app"] == "GENESIS"


def test_register_login_and_project_crud():
    # Register user A
    reg_a = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "full_name": "Alice Analyst", "password": "StrongPassword123!"},
    )
    assert reg_a.status_code == 201
    token_a = reg_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Duplicate email rejected
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "alice@example.com", "full_name": "Alice", "password": "StrongPassword123!"},
    )
    assert dup.status_code == 409

    # Login
    login_a = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123!"},
    )
    assert login_a.status_code == 200

    # /auth/me
    me = client.get("/api/v1/auth/me", headers=headers_a)
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Unauthorized request rejected
    unauth = client.get("/api/v1/projects")
    assert unauth.status_code == 401

    # Create project
    proj = client.post(
        "/api/v1/projects",
        json={"name": "Customer Churn", "description": "Churn modeling"},
        headers=headers_a,
    )
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    # Register user B and verify isolation
    reg_b = client.post(
        "/api/v1/auth/register",
        json={"email": "bob@example.com", "full_name": "Bob Reviewer", "password": "StrongPassword123!"},
    )
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}
    forbidden = client.get(f"/api/v1/projects/{project_id}", headers=headers_b)
    assert forbidden.status_code == 403

    # Dashboard summary
    summary = client.get("/api/v1/projects/dashboard/summary", headers=headers_a)
    assert summary.status_code == 200
    assert summary.json()["project_count"] == 1
