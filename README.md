# GENESIS — Autonomous AI Data Scientist

**From Raw Data to Intelligent Decisions.**

GENESIS is a modular, full-stack Data Science, Machine Learning, Agentic AI, Explainable AI, and MLOps platform built with **FastAPI**, **React + TypeScript**, **Scikit-learn**, **XGBoost**, **Optuna**, **SHAP**, and **LangGraph**. It runs **100% locally on Windows** using SQLite and deterministic analytics engines—requiring **no paid APIs, no Docker, no Redis, and no external LLM** for its core end-to-end Data Science workflow, while offering optional **Ollama** (local), **Groq** (opt-in cloud), and **Docker Compose** support.

---

## Table of Contents

- [Key Capabilities](#key-capabilities)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [The 13 Specialized AI Agents](#the-13-specialized-ai-agents)
- [Frontend Dashboard (16 Pages)](#frontend-dashboard-16-pages)
- [Project Structure](#project-structure)
- [Quick Start (Windows Local Mode)](#quick-start-windows-local-mode)
- [Docker Deployment](#docker-deployment)
- [API Overview (`/api/v1`)](#api-overview-apiv1)
- [Sample Datasets](#sample-datasets)
- [Security Controls](#security-controls)
- [Verified Test & Build Status](#verified-test--build-status)
- [Documentation](#documentation)
- [License](#license)

---

## Key Capabilities

- **Multi-Format & Read-Only SQL Ingestion**: Upload CSV, Excel (`.xlsx`/`.xls`), JSON, and Parquet files, or import data via strictly validated read-only `SELECT` SQL queries. Original raw files are preserved untouched and snapshotted into versioned Parquet files.
- **Data Understanding & Transparent Quality Scoring**: Automatic semantic type detection (`numeric`, `categorical`, `boolean`, `datetime`, `text`, `identifier`), duplicate/missingness counts, target variable suggestions, and an explainable `0–100` Data Quality Score (`0.40*completeness + 0.25*uniqueness + 0.20*validity + 0.15*consistency`).
- **Non-Destructive Cleaning & Data Time Machine**: Preview deduplication, missing value imputation (`median`, `mean`, `mode`, `drop_rows`), IQR outlier clipping, category standardization, and column drops before applying. Every applied change creates a new dataset version with one-click restore/undo.
- **Automated EDA & Time-Series Forecasting**: Numeric correlation heatmaps, distributions, categorical counts, missingness summaries, target insights, and Holt-Winters / Ridge linear trend forecasting with naive baseline comparisons and 95% confidence bounds.
- **Leakage-Free ML & Optuna AutoML**: Automatic train/test splitting prior to fitting Scikit-learn `ColumnTransformer` pipelines (`SimpleImputer`, `StandardScaler`/`RobustScaler`, `OneHotEncoder`), automatic `DummyClassifier`/`DummyRegressor` baselines, Classification, Regression, Clustering (`KMeans`, `DBSCAN`), and bounded Optuna hyperparameter tuning.
- **Independent Verification & AI Analyst–Reviewer Debate**: Heuristic checks flag potential target leakage (`|r| >= 0.95`), train/test row overlap, class imbalance, overfitting, and baseline lift. An independent Reviewer Agent challenges proposed findings against computed metrics and saves accepted/rejected reasons.
- **Explainable AI (SHAP) & What-If Simulation**: SHAP TreeExplainer/LinearExplainer global attributions (with permutation importance fallback and explicit non-causation disclaimers), plus an interactive What-If Simulation Studio with class probability distributions.
- **MLOps Drift Monitoring & Report Exports**: KS-test and Population Stability Index (PSI) feature drift detection, IsolationForest anomaly detection, SHA-256 verified model artifacts, approval-gated retraining proposals, and downloadable **HTML**, **PDF**, and **Excel (`.xlsx`)** reports.

---

## System Architecture

```mermaid
flowchart TB
    UI["React 18 + TypeScript + Vite + Tailwind CSS (16 Pages)"]
    API["FastAPI Server (/api/v1 REST + SSE) & Security Middleware"]
    AUTH["Argon2id + HS256 JWT Auth & Project Ownership Isolation"]
    JOBS["In-Process Background Worker (ThreadPoolExecutor + Live Job Progress)"]
    AGENTS["LangGraph 13-Agent Orchestrator & Analyst–Reviewer Debate"]
    LLM["Optional LLM Layer: None (Deterministic) / Ollama (Local) / Groq (Opt-In)"]
    DATA["Data Engine: Loaders, Profiling, Cleaning, Versioning, EDA"]
    ML["ML & AutoML Engine: Scikit-learn, XGBoost, Optuna, SHAP, Forecasting, Anomalies"]
    VERIFY["Verification Engine: Leakage, Overlap, Imbalance & Overfitting Checks"]
    MLOPS["Model Registry (SHA-256), Drift (KS/PSI) & Reports (HTML/PDF/XLSX)"]
    DB["SQLite (Local) / PostgreSQL (Prod) — 20 Relational Tables"]
    STORE["Managed Local Storage: raw, processed, trained_models, experiments, reports, logs"]

    UI --> API
    API --> AUTH
    API --> JOBS
    API --> AGENTS
    AGENTS --> LLM
    JOBS --> DATA
    JOBS --> ML
    AGENTS --> DATA
    AGENTS --> ML
    ML --> VERIFY
    API --> MLOPS
    API --> DB
    DATA --> STORE
    ML --> STORE
    MLOPS --> STORE
```

---

## Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router, TanStack Query, Zustand, Recharts, Lucide Icons |
| **Backend** | Python 3.10+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, SlowAPI |
| **Security** | `argon2-cffi` (Argon2id), `PyJWT` (HS256), path traversal guards, filename sanitization, SHA-256 artifact checks |
| **Data & ML** | Pandas, NumPy, SciPy, Statsmodels, PyArrow, OpenPyXL, Pandera, Scikit-learn, XGBoost, Optuna, SHAP, Joblib |
| **Agentic AI** | LangGraph (`StateGraph`), `langchain-core`, `httpx`, optional Ollama / Groq providers |
| **MLOps & Reporting** | MLflow, ReportLab (PDF), Jinja2/HTML, OpenPyXL (Excel), KS-test & PSI drift monitoring |
| **Testing & DevOps** | Pytest, Docker, Docker Compose, GitHub Actions CI, PowerShell automation scripts |

---

## The 13 Specialized AI Agents

Orchestrated via LangGraph (`backend/app/agents/orchestrator.py`):

1. **Master Orchestrator** — Plans workflow stages, routes execution, tracks state, and creates human-in-the-loop approval checkpoints.
2. **Data Ingestion Agent** — Validates CSV, XLSX, JSON, Parquet, and read-only SQL inputs; creates versioned Parquet snapshots.
3. **Data Understanding Agent** — Infers column semantic types, identifiers, target candidates, and computes the 0–100 Data Quality Score.
4. **Data Cleaning Agent** — Previews and applies non-destructive deduplication, imputation, outlier clipping, and standardization.
5. **EDA Agent** — Computes descriptive statistics, correlation matrices, histograms, and target relationships.
6. **Feature Engineering Agent** — Builds leakage-free `ColumnTransformer` pipelines fit strictly on training folds.
7. **Machine Learning Agent** — Selects and trains task-appropriate baselines and candidate models.
8. **AutoML Agent** — Runs bounded Optuna TPE hyperparameter optimization with cross-validation.
9. **Verification Agent** — Independently flags target leakage, split overlap, class imbalance, overfitting, and underfitting.
10. **Explainable AI Agent** — Computes SHAP / permutation feature attributions and plain-language summaries.
11. **Business Intelligence Agent** — Separates observed facts, risks, rejected claims, and recommendations.
12. **Reporting Agent** — Exports HTML, PDF, and Excel reports.
13. **Model Monitoring Agent** — Computes KS-test and PSI drift metrics and proposes retraining approvals.

---

## Frontend Dashboard (16 Pages)

All sidebar views connect to live `/api/v1` backend endpoints with dark/light themes, responsive mobile drawer, active project/dataset selectors, and toast notifications:

1. **Overview** (`Dashboard.tsx`) — Live KPIs, 7-stage lifecycle stepper, model summary, and recent audited activity.
2. **Projects** (`Projects.tsx`) — Create, search, edit, select, and delete projects.
3. **Dataset Explorer** (`DatasetExplorer.tsx`) — Drag-and-drop upload, read-only SQL import, quality breakdown, column stats, searchable preview, and Data Time Machine versions.
4. **Data Cleaning** (`DataCleaning.tsx`) — Deduplication, imputation, IQR clipping, category standardization, column drops, preview approve/reject, and version undo.
5. **EDA Studio** (`EDAStudio.tsx`) — Interactive correlation heatmap, histograms, category bar charts, target insights, and time-series forecasting.
6. **Feature Engineering** (`FeatureEngineering.tsx`) — Scaler, `SelectKBest`, PCA, and column inclusion pipeline simulator.
7. **ML Laboratory** (`MLLaboratory.tsx`) — Task-aware algorithm selection, live background job progress & cancellation, leaderboard chart, confusion matrix, and Verification Report.
8. **AutoML Experiments** (`AutoMLExperiments.tsx`) — Bounded Optuna search and clickable experiment drill-downs.
9. **AI Agent Control Center** (`AgentCenter.tsx`) — 13-agent catalog, LangGraph workflow runner, Analyst–Reviewer Debate output, persisted execution telemetry, and approval queue.
10. **Explainable AI** (`ExplainableAI.tsx`) — Global SHAP/permutation bar chart, attribution percentage shares, and causation disclaimer.
11. **GENESIS AI Chat** (`GenesisChat.tsx`) — Natural-language analysis routed to allowlisted analytical tools with persisted conversation history and evidence tags.
12. **Simulation Studio** (`Simulation.tsx`) — Sample-row prefill, What-If inference, probability chart, and hypothetical disclaimer.
13. **Model Registry** (`ModelRegistry.tsx`) — Stage/production badges, one-click deployment promotion, and inline REST prediction tester.
14. **Model Monitoring** (`Monitoring.tsx`) — Prediction counts, latency telemetry, per-feature KS/PSI drift check, and IsolationForest anomaly detection.
15. **Reports** (`Reports.tsx`) — Generate and download HTML, PDF, and Excel reports with in-browser HTML preview.
16. **Settings** (`Settings.tsx`) — Account profile, theme switch, LLM provider status, and security posture overview.

---

## Project Structure

```text
GENESIS/
├── .github/workflows/ci.yml       # GitHub Actions CI (Pytest + Vite build)
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, CORS, rate limiting, lifespan
│   │   ├── core/                  # Config, Argon2/JWT security, logging, exceptions
│   │   ├── api/v1/                # auth, projects, datasets, training, agents, monitoring, reports, jobs
│   │   ├── agents/                # orchestrator.py (LangGraph 13-agent workflow & debate)
│   │   ├── data_engine/           # loaders, profiling, cleaning, eda
│   │   ├── ml_engine/             # preprocessing, trainer, advanced (forecast/anomalies), explainability, leakage_detection
│   │   ├── llm/                   # providers.py (None / Ollama / Groq with privacy guard)
│   │   ├── models/                # 20-table SQLAlchemy ORM
│   │   ├── schemas/               # Pydantic request/response schemas
│   │   ├── database/              # SQLAlchemy engine & session
│   │   ├── monitoring/            # KS-test & PSI drift detection
│   │   ├── reporting/             # HTML, PDF (ReportLab), Excel (OpenPyXL) generators
│   │   └── workers/               # Background ThreadPoolExecutor & SSE streaming
│   ├── migrations/                # Alembic configuration
│   ├── tests/                     # Pytest integration, ML, cleaning & security tests
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/            # AppLayout (collapsible 16-item sidebar) & common UI
│   │   ├── pages/                 # All 16 application views
│   │   ├── services/              # Axios API client
│   │   ├── stores/                # Zustand global state & toasts
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── package.json
│   └── vite.config.ts
├── sample_datasets/               # 5 generated demonstration CSV datasets
├── scripts/                       # setup.ps1, start.ps1, stop.ps1, run_backend.ps1, run_frontend.ps1, seed_demo.py
├── storage/                       # raw, processed, trained_models, experiments, reports, logs
├── docs/                          # ARCHITECTURE, API, AGENTS, INSTALLATION, USER_GUIDE, SECURITY, DEVELOPMENT_PROGRESS, INTERVIEW_AND_RESUME
├── Dockerfile.backend
├── Dockerfile.frontend
├── docker-compose.yml
├── .env.example
└── LICENSE
```

---

## Quick Start (Windows Local Mode)

### 1. Initial Setup
```powershell
.\scripts\setup.ps1
```
*(Creates `.env` from `.env.example`, initializes `backend\.venv`, installs Python dependencies, and installs frontend `npm` packages.)*

### 2. Generate Sample Datasets (Optional)
```powershell
.\backend\.venv\Scripts\python.exe .\scripts\seed_demo.py
```

### 3. Run the Application

**Option A — Single command (starts both in background):**
```powershell
.\scripts\start.ps1
# Stop both later with:
.\scripts\stop.ps1
```

**Option B — Two separate terminals (recommended for development):**
- Terminal 1 (Backend on `http://127.0.0.1:8000`, Swagger at `/docs`):
  ```powershell
  .\scripts\run_backend.ps1
  ```
- Terminal 2 (Frontend on `http://localhost:5173`):
  ```powershell
  .\scripts\run_frontend.ps1
  ```

Open **`http://localhost:5173`**, register an account, create a project, and upload a dataset from `sample_datasets/`.

---

## Docker Deployment

```bash
docker compose up --build
```
- **Frontend UI**: `http://localhost:3000`
- **Backend API & Swagger Docs**: `http://localhost:8000/docs`

---

## API Overview (`/api/v1`)

| Category | Endpoints |
| :--- | :--- |
| **System & Auth** | `GET /health`, `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `GET /api/v1/auth/me` |
| **Projects** | `POST /api/v1/projects`, `GET /api/v1/projects`, `GET/PATCH/DELETE /api/v1/projects/{id}`, `GET /api/v1/projects/dashboard/summary` |
| **Datasets** | `POST /api/v1/datasets/upload`, `POST /api/v1/datasets/import-sql`, `GET /api/v1/datasets/{id}/preview`, `GET /api/v1/datasets/{id}/profile`, `POST /api/v1/datasets/{id}/clean`, `GET /api/v1/datasets/{id}/versions`, `POST /api/v1/datasets/{id}/versions/{vid}/restore`, `POST /api/v1/datasets/{id}/analyze` |
| **ML & AutoML** | `POST /api/v1/training/start`, `POST /api/v1/experiments/start`, `GET /api/v1/experiments/{id}`, `GET /api/v1/jobs/{id}`, `POST /api/v1/jobs/{id}/cancel`, `GET /api/v1/jobs/{id}/stream` |
| **Models & XAI** | `GET /api/v1/models/project/{project_id}`, `GET /api/v1/models/{id}/metrics`, `GET /api/v1/models/{id}/explain`, `POST /api/v1/models/{id}/predict`, `POST /api/v1/models/{id}/deploy` |
| **Agents & Chat** | `GET /api/v1/agents/catalog`, `POST /api/v1/agents/run`, `GET /api/v1/agents/executions/{project_id}`, `GET /api/v1/agents/approvals/{project_id}`, `POST /api/v1/agents/approvals/{id}/decide`, `POST /api/v1/chat`, `GET /api/v1/chat/conversations/{project_id}` |
| **Analytics & MLOps** | `POST /api/v1/analytics/forecast`, `POST /api/v1/analytics/anomalies`, `GET /api/v1/monitoring/{model_id}`, `POST /api/v1/monitoring/{model_id}/drift` |
| **Reports** | `POST /api/v1/reports/generate`, `GET /api/v1/reports/project/{project_id}`, `GET /api/v1/reports/{id}/download` |

---

## Sample Datasets

Generated in `sample_datasets/` via `scripts/seed_demo.py` (all synthetic, clearly labeled):
- `customer_churn.csv` — Binary churn classification (300 rows)
- `house_prices.csv` — Housing price regression (300 rows)
- `retail_sales_forecast.csv` — Daily time-series forecasting with trend & weekly seasonality (120 rows)
- `customer_segmentation.csv` — Unsupervised clustering (240 rows)
- `data_quality_leakage_demo.csv` — Contains missing values, duplicate rows, extreme outliers, whitespace inconsistencies, and a deliberately leaking column (`leaked_target_copy`) to demonstrate the Cleaning Studio and Verification Agent.

---

## Security Controls

- **Argon2id** password hashing and expiring **HS256 JWT** authentication.
- **Project Ownership Isolation** enforced across all project, dataset, experiment, model, job, and report routes.
- **File & Path Safety**: Filename sanitization (`sanitize_filename`), configurable upload limits (`MAX_UPLOAD_SIZE_MB`), and strict directory containment (`safe_resolve_path`).
- **Read-Only SQL**: Rejects non-`SELECT` statements, multi-statement `;` queries, and mutating SQL keywords.
- **Artifact Integrity**: Saved `joblib` pipelines are restricted to `storage/trained_models` and verified against stored SHA-256 digests prior to loading.
- **Safe AI Routing**: Chat translates queries into allowlisted analytical tools—no unrestricted LLM-generated Python or SQL is executed. External LLM data transmission (`GROQ_API_KEY`) is disabled by default (`ALLOW_EXTERNAL_LLM_DATA_TRANSMISSION=false`).

---

## Verified Test & Build Status

- **Backend Integration & Security Tests** (`pytest -c backend/pytest.ini backend/tests -v`): **7 / 7 passed**
  - `test_auth_projects.py` (health check, registration, login, project CRUD, cross-user 403 isolation)
  - `test_mvp_pipeline.py` (upload → profile → clean → EDA → training → leakage verification flag → SHAP → deploy → simulation predict)
  - `test_cleaning.py` (boolean IQR safety, category standardization, preview/apply/restore)
  - `test_agents_monitoring_reports.py` (LangGraph 13-agent workflow, Analyst–Reviewer debate, approvals, chat, forecasting, anomalies, drift, HTML/PDF/XLSX reports, invalid upload & SQL injection guards)
- **Frontend Production Build** (`tsc -b && vite build`): **0 TypeScript errors**, 2,132 modules bundled cleanly.

---

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [API Reference](docs/API.md)
- [Multi-Agent Architecture](docs/AGENTS.md)
- [Installation Guide](docs/INSTALLATION.md)
- [User Guide](docs/USER_GUIDE.md)
- [Security Architecture](docs/SECURITY.md)
- [Development Progress Tracker](docs/DEVELOPMENT_PROGRESS.md)
- [Résumé & Interview Guide](docs/INTERVIEW_AND_RESUME.md)

---

## License

Licensed under the [MIT License](LICENSE).
