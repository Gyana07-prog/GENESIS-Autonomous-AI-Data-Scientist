# GENESIS REST API Reference (`/api/v1`)

Interactive OpenAPI/Swagger documentation is available at `http://127.0.0.1:8000/docs` when the backend is running.

## Key Endpoints

### System & Auth
- `GET /health` — Backend health and active LLM provider status
- `POST /api/v1/auth/register` — Register user (Argon2id hashed password, returns JWT)
- `POST /api/v1/auth/login` — Authenticate and receive JWT
- `GET /api/v1/auth/me` — Current authenticated user profile

### Projects & Datasets
- `POST /api/v1/projects`, `GET /api/v1/projects`, `GET /api/v1/projects/{id}`, `PATCH /api/v1/projects/{id}`, `DELETE /api/v1/projects/{id}`
- `GET /api/v1/projects/dashboard/summary` — Live counts and recent audited activities
- `POST /api/v1/datasets/upload` — Upload CSV, XLSX, JSON, or Parquet
- `POST /api/v1/datasets/import-sql` — Restricted read-only `SELECT` SQL import
- `GET /api/v1/datasets/{id}/preview` — Paginated row preview
- `GET /api/v1/datasets/{id}/profile` — Schema, missingness, target candidates & quality score
- `POST /api/v1/datasets/{id}/clean` — Preview or apply cleaning operations (creates new `DatasetVersion`)
- `GET /api/v1/datasets/{id}/versions` & `POST /api/v1/datasets/{id}/versions/{vid}/restore` — Data Time Machine
- `POST /api/v1/datasets/{id}/analyze` — Exploratory Data Analysis & Plotly/Recharts specs

### ML, AutoML, Explainability & Predictions
- `POST /api/v1/training/start` & `POST /api/v1/experiments/start` — Start async training / Optuna AutoML
- `GET /api/v1/jobs/{id}`, `POST /api/v1/jobs/{id}/cancel`, `GET /api/v1/jobs/{id}/stream` (SSE)
- `GET /api/v1/experiments/{id}`, `GET /api/v1/models/project/{project_id}`
- `GET /api/v1/models/{id}/metrics`, `GET /api/v1/models/{id}/explain`
- `POST /api/v1/models/{id}/predict` (supports `is_simulation: true` for What-If Studio)
- `POST /api/v1/models/{id}/deploy` — Promote model version to production

### Agents, Chat, Analytics, Monitoring & Reports
- `GET /api/v1/agents/catalog`, `POST /api/v1/agents/run`, `GET /api/v1/agents/approvals/{project_id}`, `POST /api/v1/agents/approvals/{id}/decide`
- `POST /api/v1/chat` — Natural language analysis routed to allowlisted tools
- `POST /api/v1/analytics/forecast` & `POST /api/v1/analytics/anomalies`
- `GET /api/v1/monitoring/{model_id}` & `POST /api/v1/monitoring/{model_id}/drift`
- `POST /api/v1/reports/generate` & `GET /api/v1/reports/{id}/download` (`html`, `pdf`, `xlsx`)
