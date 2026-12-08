# GENESIS — Résumé Summary, Architectural Trade-offs & Interview Prep

*(All descriptions below strictly reflect implemented and verified features in this repository.)*

## 1. Résumé-Ready Project Description

**GENESIS — Autonomous AI Data Scientist** | *Python, FastAPI, LangGraph, Scikit-learn, XGBoost, Optuna, SHAP, React, TypeScript, SQLAlchemy*
- Architected an end-to-end Data Science & MLOps platform automating dataset ingestion (CSV, Excel, JSON, Parquet, read-only SQL), quality scoring, non-destructive versioned cleaning, EDA, leakage-free AutoML, SHAP explainability, and drift monitoring.
- Built a **LangGraph 13-agent workflow** featuring an **AI Analyst–Reviewer Debate System** and **Verification Agent** that flags potential target leakage (`|r| >= 0.95`), train/test row overlap, class imbalance, and overfitting against dummy baselines.
- Engineered secure FastAPI REST/SSE APIs with Argon2id + JWT auth, project ownership isolation, SHA-256 verified model artifacts, and a 16-page React + TypeScript dashboard.

## 2. Key Architectural Trade-Offs
- **Deterministic Core First vs. LLM-First**: Core analytics, profiling, ML, verification, and reporting execute deterministically in Python without requiring an LLM; Ollama (local) and Groq (cloud, opt-in) are optional narrative layers. This guarantees reproducibility, zero paid API dependencies, and zero fabricated metrics.
- **SQLite + In-Process ThreadPoolExecutor vs. Postgres + Redis**: Defaulting to SQLite (`PRAGMA foreign_keys=ON`) and `ThreadPoolExecutor` enables zero-infrastructure Windows execution while preserving a clean upgrade path via `DATABASE_URL` and `USE_REDIS_QUEUE`.
- **Allowlisted Tool Routing vs. Dynamic Code Execution**: GENESIS AI Chat maps natural-language questions to validated analytical services rather than executing LLM-generated Python or SQL, preventing arbitrary code execution and SQL injection.

## 3. Known Limitations (Honest Scope)
- **Single-Node Worker**: In-process `ThreadPoolExecutor` handles up to 4 concurrent jobs locally; multi-worker horizontal scaling requires enabling an external queue such as Redis/RQ.
- **Classification Cardinality Cap**: Supervised classification caps target cardinality at 50 classes (and drops singleton `<2`-sample classes) so stratified splits and XGBoost label encoding remain well-defined.
- **Heuristic Verification**: Leakage and overfitting checks catch common analytical failures (`|r| >= 0.95`, split row overlap, baseline lift) but are explicitly labeled as heuristics rather than formal correctness proofs.
- **No Playwright Browser E2E Suite Yet**: Automated testing currently covers backend API/ML/security integration (`pytest`, 5/5 passing) and frontend TypeScript/Vite compilation (`tsc -b && vite build`), plus real-dataset end-to-end API verification (`cleaned_smartphone_data5.csv`).

## 4. Technical Interview Questions (Based on GENESIS)
1. **How does GENESIS prevent data leakage during preprocessing and feature selection?**  
   *Answer*: `train_test_split` runs first on the raw feature matrix; stateful transformers (`SimpleImputer`, `StandardScaler`/`RobustScaler`, `OneHotEncoder`) are composed inside a Scikit-learn `ColumnTransformer` + `Pipeline` fit strictly on `X_train` (and inside CV folds during Optuna tuning).
2. **Why did `XGBClassifier` fail on high-cardinality/singleton-class targets, and how did you solve it?**  
   *Answer*: Fitting `LabelEncoder` across the full dataset left gaps in `y_train` (`0..K-1` non-contiguous) when rare classes landed only in `y_test`. Capping classification targets at 50 classes, dropping singleton classes (`<2` rows), stratifying when feasible, and re-encoding contiguously on `y_train` eliminates the failure.
3. **How do you safely load serialized `joblib` model pipelines?**  
   *Answer*: Artifacts are restricted to `storage/trained_models` via `safe_resolve_path`, and their SHA-256 hash is recomputed and compared against `model_versions.artifact_sha256` before `joblib.load()`.
4. **How does the Analyst–Reviewer Debate prevent hallucinated insights?**  
   *Answer*: The Analyst proposes claims tied to computed profile/EDA/experiment metrics, and the Reviewer checks sample size (`>= 30`), correlation magnitude (`|r| >= 0.25`), baseline lift, and Verification Agent leakage flags before accepting or rejecting each claim.
