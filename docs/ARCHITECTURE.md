# GENESIS — System Architecture & Implementation Plan

## 1. Overview
**GENESIS (Autonomous AI Data Scientist)** is a modular, production-oriented Data Science, Machine Learning, Agentic AI, and MLOps platform designed to run locally on Windows (lightweight SQLite + in-process async workers) as well as in containerized production (PostgreSQL + Redis + Docker).

## 2. Layered Architecture

```
+-------------------------------------------------------------------+
| 1. React + TypeScript + Vite + Tailwind Frontend (16 Views)       |
+-------------------------------------------------------------------+
                               | REST (/api/v1) + SSE/WebSocket
+-------------------------------------------------------------------+
| 2. FastAPI Application Server & Security Middleware               |
|    (Argon2 + JWT Auth, Rate Limiting, CORS, Input Validation)     |
+-------------------------------------------------------------------+
                               |
+-------------------------------------------------------------------+
| 3. Service & Orchestration Layer                                  |
|    - Project, Dataset & Version Services (Data Time Machine)      |
|    - Background Job Manager (Async Worker + Progress Stream)      |
|    - LangGraph Multi-Agent Orchestrator (13 Specialized Agents)   |
|    - Optional LLM Providers (Ollama Local / Groq Cloud / None)    |
+-------------------------------------------------------------------+
                               |
+-------------------------------------------------------------------+
| 4. Deterministic Core Engines                                     |
|    - Data Engine: Loaders, Profiling, Cleaning, EDA, Stats        |
|    - ML Engine: Preprocessing, Classification, Regression,        |
|      Clustering, AutoML (Optuna), Forecasting, Anomaly Detection  |
|    - Verification Engine: Leakage, Overfitting, Analyst-Reviewer  |
|    - Explainability Engine: SHAP & Feature Importance             |
|    - Monitoring & Reporting Engine: Drift (Evidently/PSI/KS),     |
|      PDF / HTML / Excel / Model Cards                             |
+-------------------------------------------------------------------+
                               |
+-------------------------------------------------------------------+
| 5. Persistence & Artifact Storage                                 |
|    - SQLite / PostgreSQL (20 Relational Tables + Alembic)         |
|    - Managed File Storage (raw, processed, models, reports, logs) |
+-------------------------------------------------------------------+
```

## 3. Core Design Principles
1. **Deterministic Core First**: All ingestion, profiling, cleaning, EDA, ML, AutoML, verification, XAI, and reporting work deterministically without requiring an external or local LLM.
2. **Zero Data Leakage**: Train/test splitting happens before any stateful preprocessing (`StandardScaler`, encoders, imputers, feature selection). Preprocessing + model are saved as a single Scikit-learn `Pipeline`.
3. **Evidence Traceability**: Every AI-generated insight or debate conclusion links to computed statistics, dataset versions, or evaluation runs.
4. **Safe Execution**: No unrestricted LLM-generated Python or SQL execution; natural-language requests map to allowlisted, schema-validated analytical tools. No untrusted `pickle`/`joblib` loading from user uploads.
5. **Non-Blocking Jobs**: Long-running training, AutoML, and report generation execute asynchronously with persisted job state and live progress updates.
