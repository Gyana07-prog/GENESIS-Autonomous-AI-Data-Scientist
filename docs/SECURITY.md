# GENESIS Security Architecture

- **Authentication**: Argon2id password hashing (`argon2-cffi`) and HS256 JWT tokens with expiration (`PyJWT`).
- **Authorization**: Every project, dataset, experiment, model, job, and report enforces owner verification (`get_owned_project` / `_verify_project`).
- **File & Path Safety**: Uploaded filenames are sanitized (`sanitize_filename`), file sizes are bounded (`MAX_UPLOAD_SIZE_MB`), and all storage paths are validated against base directories (`safe_resolve_path`).
- **Read-Only SQL**: `load_from_readonly_sql` rejects non-`SELECT` statements, multi-statement `;` queries, and mutating keywords (`DROP`, `DELETE`, `INSERT`, `UPDATE`, `ALTER`, `ATTACH`, `PRAGMA`).
- **Model Artifact Integrity**: Saved `joblib` bundles are stored with a SHA-256 digest in `model_versions.artifact_sha256` and verified against `storage/trained_models` before loading.
- **Safe AI Execution**: Natural-language chat routes to allowlisted deterministic tools—no unrestricted LLM-generated Python or SQL is ever executed. External LLM transmission (Groq) is disabled by default (`ALLOW_EXTERNAL_LLM_DATA_TRANSMISSION=false`).
