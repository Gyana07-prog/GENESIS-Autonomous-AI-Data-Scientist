# GENESIS Multi-Agent Architecture

GENESIS orchestrates 13 specialized agents via **LangGraph** (`backend/app/agents/orchestrator.py`):

1. **Master Orchestrator** — Plans workflow stages, routes tasks, logs executions, and manages human-in-the-loop approval checkpoints.
2. **Data Ingestion Agent** — Validates CSV, XLSX, JSON, Parquet, and read-only SQL inputs; preserves raw files and creates versioned Parquet snapshots.
3. **Data Understanding Agent** — Infers semantic types, identifiers, target candidates, and computes a transparent 0–100 Data Quality Score.
4. **Data Cleaning Agent** — Previews and applies non-destructive deduplication, imputation, outlier clipping, and standardization.
5. **EDA Agent** — Computes correlations, histograms, categorical counts, and target relationships.
6. **Feature Engineering Agent** — Builds leakage-free Scikit-learn `ColumnTransformer` pipelines fit strictly on training folds.
7. **Machine Learning Agent** — Trains Dummy baselines plus Classification, Regression, and Clustering candidates.
8. **AutoML Agent** — Runs bounded Optuna hyperparameter optimization with cross-validation.
9. **Verification Agent** — Independently flags potential target leakage (`|r| >= 0.95`), train/test row overlap, class imbalance, overfitting, and underfitting.
10. **Explainable AI Agent** — Computes SHAP Tree/Linear explanations (with permutation importance fallback).
11. **Business Intelligence Agent** — Separates observed facts, risks, rejected claims, and recommendations.
12. **Reporting Agent** — Exports HTML, PDF, and Excel reports.
13. **Model Monitoring Agent** — Computes KS-test and PSI drift metrics and proposes retraining approvals.

## AI Analyst–Reviewer Debate
`run_analyst_reviewer_debate` proposes findings from computed statistics and subjects each claim to an independent Reviewer that accepts or rejects claims based on sample size, correlation thresholds, baseline lift, and Verification Agent leakage flags.
