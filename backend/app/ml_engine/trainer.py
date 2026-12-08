"""Core Machine Learning & AutoML Engine (Phases 09-10)."""

import hashlib
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import joblib
import numpy as np
import optuna
import pandas as pd
from sklearn.cluster import DBSCAN, KMeans
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import Lasso, LinearRegression, LogisticRegression, Ridge
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    confusion_matrix,
    davies_bouldin_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    silhouette_score,
)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder
from sklearn.svm import SVC, SVR
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor
from xgboost import XGBClassifier, XGBRegressor

from app.core.exceptions import GenesisError
from app.ml_engine.explainability import compute_global_explanations
from app.ml_engine.leakage_detection import check_data_and_model_verification
from app.ml_engine.preprocessing import (
    build_preprocessor,
    extract_datetime_features,
    identify_feature_columns,
)

optuna.logging.set_verbosity(optuna.logging.WARNING)


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def infer_task_type(df: pd.DataFrame, target_column: Optional[str]) -> str:
    if not target_column:
        return "clustering"
    if target_column not in df.columns:
        raise GenesisError(f"Target column '{target_column}' not found in dataset.")
    s = df[target_column].dropna()
    if len(s) == 0:
        raise GenesisError(f"Target column '{target_column}' has no non-null values.")
    if pd.api.types.is_numeric_dtype(s) and s.nunique() > 15:
        return "regression"
    return "classification"


def _evaluate_classification(y_true, y_pred, y_prob=None) -> Dict[str, Any]:
    avg = "binary" if len(np.unique(y_true)) == 2 else "weighted"
    metrics: Dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, average=avg, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, average=avg, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, average=avg, zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
    }
    if y_prob is not None and len(np.unique(y_true)) == 2:
        try:
            pos_prob = y_prob[:, 1] if y_prob.ndim == 2 else y_prob
            metrics["roc_auc"] = round(float(roc_auc_score(y_true, pos_prob)), 4)
            metrics["pr_auc"] = round(float(average_precision_score(y_true, pos_prob)), 4)
        except Exception:
            pass
    return metrics


def _evaluate_regression(y_true, y_pred) -> Dict[str, Any]:
    mse = float(mean_squared_error(y_true, y_pred))
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 4),
        "mse": round(mse, 4),
        "rmse": round(float(np.sqrt(mse)), 4),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
    }


def _select_candidate_models(
    task_type: str,
    n_rows: int,
    requested_algorithms: Optional[List[str]] = None,
) -> List[Tuple[str, Any, bool]]:
    """Return (algorithm_name, estimator, is_baseline) suited to dataset size & task."""
    if task_type == "classification":
        catalog: Dict[str, Any] = {
            "dummy_baseline": DummyClassifier(strategy="most_frequent"),
            "logistic_regression": LogisticRegression(max_iter=1000, random_state=42),
            "decision_tree": DecisionTreeClassifier(max_depth=8, random_state=42),
            "random_forest": RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1),
            "xgboost": XGBClassifier(n_estimators=100, max_depth=5, learning_rate=0.1, random_state=42, eval_metric="logloss"),
            "knn": KNeighborsClassifier(n_neighbors=5),
            "naive_bayes": GaussianNB(),
        }
        if n_rows <= 5000:
            catalog["svm"] = SVC(probability=True, random_state=42)
        default_order = ["dummy_baseline", "logistic_regression", "random_forest", "xgboost"]
    elif task_type == "regression":
        catalog = {
            "dummy_baseline": DummyRegressor(strategy="median"),
            "linear_regression": LinearRegression(),
            "ridge": Ridge(alpha=1.0, random_state=42),
            "lasso": Lasso(alpha=0.1, random_state=42),
            "decision_tree": DecisionTreeRegressor(max_depth=8, random_state=42),
            "random_forest": RandomForestRegressor(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1),
            "xgboost": XGBRegressor(n_estimators=100, max_depth=5, learning_rate=0.1, random_state=42),
            "knn": KNeighborsRegressor(n_neighbors=5),
        }
        if n_rows <= 5000:
            catalog["svr"] = SVR()
        default_order = ["dummy_baseline", "ridge", "random_forest", "xgboost"]
    else:
        catalog = {
            "kmeans": KMeans(n_clusters=3, n_init="auto", random_state=42),
            "dbscan": DBSCAN(eps=0.5, min_samples=5),
        }
        default_order = ["kmeans", "dbscan"]

    selected_names = requested_algorithms if requested_algorithms else default_order
    if task_type in ("classification", "regression") and "dummy_baseline" not in selected_names:
        selected_names = ["dummy_baseline"] + list(selected_names)

    result = []
    for name in selected_names:
        if name in catalog:
            result.append((name, catalog[name], name == "dummy_baseline"))
    return result


def _tune_with_optuna(
    algo_name: str,
    task_type: str,
    preprocessor: Pipeline,
    X_train: pd.DataFrame,
    y_train: pd.Series,
    n_trials: int = 8,
    timeout_seconds: int = 30,
) -> Tuple[Any, Dict[str, Any]]:
    """Run bounded Optuna hyperparameter tuning on training data using 3-fold CV."""
    scoring = "f1_weighted" if task_type == "classification" else "r2"
    cv = min(3, max(2, len(X_train) // 10))

    def objective(trial: optuna.Trial) -> float:
        if algo_name == "random_forest":
            params = {
                "n_estimators": trial.suggest_int("n_estimators", 50, 180),
                "max_depth": trial.suggest_int("max_depth", 3, 16),
                "min_samples_split": trial.suggest_int("min_samples_split", 2, 10),
                "random_state": 42,
                "n_jobs": -1,
            }
            est = RandomForestClassifier(**params) if task_type == "classification" else RandomForestRegressor(**params)
        elif algo_name == "xgboost":
            params = {
                "n_estimators": trial.suggest_int("n_estimators", 50, 180),
                "max_depth": trial.suggest_int("max_depth", 2, 8),
                "learning_rate": trial.suggest_float("learning_rate", 0.02, 0.25, log=True),
                "random_state": 42,
            }
            if task_type == "classification":
                params["eval_metric"] = "logloss"
                est = XGBClassifier(**params)
            else:
                est = XGBRegressor(**params)
        else:
            return 0.0

        pipe = Pipeline([("preprocess", preprocessor), ("model", est)])
        scores = cross_val_score(pipe, X_train, y_train, cv=cv, scoring=scoring)
        return float(np.mean(scores))

    if algo_name not in ("random_forest", "xgboost"):
        return None, {}

    study = optuna.create_study(direction="maximize", sampler=optuna.samplers.TPESampler(seed=42))
    study.optimize(objective, n_trials=n_trials, timeout=timeout_seconds)
    best_params = dict(study.best_params)
    best_params["random_state"] = 42

    if algo_name == "random_forest":
        best_params["n_jobs"] = -1
        best_est = RandomForestClassifier(**best_params) if task_type == "classification" else RandomForestRegressor(**best_params)
    else:
        if task_type == "classification":
            best_params["eval_metric"] = "logloss"
            best_est = XGBClassifier(**best_params)
        else:
            best_est = XGBRegressor(**best_params)
    return best_est, best_params


def run_training_pipeline(
    df: pd.DataFrame,
    target_column: Optional[str],
    artifact_dir: Path,
    task_type: Optional[str] = None,
    algorithms: Optional[List[str]] = None,
    use_automl: bool = False,
    optuna_trials: int = 8,
    test_size: float = 0.2,
    random_seed: int = 42,
    progress_cb: Optional[Callable[[int, str], bool]] = None,
) -> Dict[str, Any]:
    """Execute leakage-free end-to-end training, evaluation, verification, and XAI."""
    t0 = time.perf_counter()
    resolved_task = task_type or infer_task_type(df, target_column)

    if progress_cb and not progress_cb(10, f"Preparing {resolved_task} dataset..."):
        raise GenesisError("Job cancelled by user.")

    working_df = df.copy()
    if resolved_task in ("classification", "regression"):
        if not target_column or target_column not in working_df.columns:
            raise GenesisError("A valid target_column is required for supervised learning.")
        working_df = working_df.dropna(subset=[target_column]).reset_index(drop=True)
        if len(working_df) < 20:
            raise GenesisError("Dataset must have at least 20 non-null target rows for training.")

    col_groups = identify_feature_columns(working_df, target_column=target_column)
    if col_groups["datetime"]:
        working_df = extract_datetime_features(working_df, col_groups["datetime"])
        col_groups = identify_feature_columns(working_df, target_column=target_column)

    feature_cols = col_groups["numeric"] + col_groups["categorical"]
    if not feature_cols:
        raise GenesisError("No usable numeric or categorical feature columns found after excluding identifiers.")

    X = working_df[feature_cols]
    artifact_dir.mkdir(parents=True, exist_ok=True)

    # Unsupervised clustering branch
    if resolved_task == "clustering":
        preprocessor = build_preprocessor(col_groups["numeric"], col_groups["categorical"])
        candidates = _select_candidate_models("clustering", len(X), algorithms)
        trained_models = []
        best_model = None
        best_score = -1.0

        for idx, (algo_name, est, _) in enumerate(candidates):
            pipe = Pipeline([("preprocess", preprocessor), ("model", est)])
            labels = pipe.fit_predict(X)
            X_trans = pipe.named_steps["preprocess"].transform(X)
            unique_labels = set(labels) - {-1}
            if len(unique_labels) >= 2:
                sil = round(float(silhouette_score(X_trans, labels)), 4)
                dbi = round(float(davies_bouldin_score(X_trans, labels)), 4)
            else:
                sil, dbi = -1.0, 999.0

            model_path = artifact_dir / f"{algo_name}.joblib"
            joblib.dump(pipe, model_path)
            sha = compute_file_sha256(model_path)
            metrics = {"silhouette_score": sil, "davies_bouldin_index": dbi, "n_clusters": len(unique_labels)}

            entry = {
                "algorithm": algo_name,
                "is_baseline": False,
                "artifact_path": str(model_path),
                "artifact_sha256": sha,
                "feature_columns": feature_cols,
                "hyperparameters": est.get_params(),
                "test_metrics": metrics,
                "train_metrics": metrics,
                "explainability": {"method": "none", "feature_importance": []},
            }
            trained_models.append(entry)
            if sil > best_score:
                best_score = sil
                best_model = entry

        return {
            "task_type": "clustering",
            "primary_metric": "silhouette_score",
            "models": trained_models,
            "best_algorithm": best_model["algorithm"] if best_model else None,
            "verification": {
                "verification_status": "passed",
                "disclaimer": "Heuristic verification checks identify common risks and do not guarantee correctness.",
                "findings": [{"check": "clustering_validation", "severity": "info", "message": "Evaluated with Silhouette & Davies-Bouldin Index."}],
            },
            "duration_ms": int((time.perf_counter() - t0) * 1000),
        }

    # Supervised classification / regression
    y = working_df[target_column]
    label_encoder = None
    if resolved_task == "classification":
        n_unique = int(y.nunique())
        if n_unique < 2:
            raise GenesisError(f"Target column '{target_column}' must have at least 2 distinct classes.")
        if n_unique > 50:
            raise GenesisError(
                f"Target column '{target_column}' has {n_unique} unique values (likely an identifier or high-cardinality text column). "
                "Classification supports up to 50 classes; choose a numeric target for regression or a lower-cardinality categorical target."
            )
        # Drop singleton classes (<2 samples) so train and test share identical class labels
        vc = y.astype(str).value_counts()
        valid_classes = set(vc[vc >= 2].index)
        if len(valid_classes) < 2:
            raise GenesisError(f"Target column '{target_column}' does not have at least 2 classes with >= 2 samples each.")
        keep_mask = y.astype(str).isin(valid_classes)
        X = X.loc[keep_mask].reset_index(drop=True)
        y = y.loc[keep_mask].reset_index(drop=True)

        label_encoder = LabelEncoder()
        y_encoded = pd.Series(label_encoder.fit_transform(y.astype(str)), index=y.index)
        n_test = int(len(X) * test_size)
        stratify = y_encoded if n_test >= len(valid_classes) else None
    else:
        y_encoded = pd.to_numeric(y, errors="coerce")
        valid_mask = y_encoded.notna()
        X = X.loc[valid_mask].reset_index(drop=True)
        y_encoded = y_encoded.loc[valid_mask].reset_index(drop=True)
        stratify = None

    X_train, X_test, y_train, y_test = train_test_split(
        X, y_encoded, test_size=test_size, random_state=random_seed, stratify=stratify
    )
    if resolved_task == "classification" and y_train.nunique() < y_encoded.nunique():
        # Re-encode contiguously on y_train and filter y_test to seen classes (required by XGBoost)
        seen = set(y_train.unique())
        test_mask = y_test.isin(seen)
        X_test = X_test.loc[test_mask].reset_index(drop=True)
        y_test = y_test.loc[test_mask].reset_index(drop=True)
        re_le = LabelEncoder()
        y_train = pd.Series(re_le.fit_transform(y_train), index=y_train.index)
        y_test = pd.Series(re_le.transform(y_test), index=y_test.index)
        if label_encoder is not None:
            label_encoder.classes_ = label_encoder.classes_[re_le.classes_]

    primary_metric = "f1" if resolved_task == "classification" else "r2"
    candidates = _select_candidate_models(resolved_task, len(X_train), algorithms)
    trained_models: List[Dict[str, Any]] = []

    best_entry: Optional[Dict[str, Any]] = None
    best_metric_val = -float("inf")
    baseline_score = 0.0

    total = max(len(candidates), 1)
    for idx, (algo_name, base_est, is_baseline) in enumerate(candidates):
        if progress_cb and not progress_cb(
            20 + int((idx / total) * 60), f"Training {algo_name}..."
        ):
            raise GenesisError("Job cancelled by user.")

        preprocessor = build_preprocessor(
            col_groups["numeric"], col_groups["categorical"], task_type=resolved_task
        )
        est = base_est
        tuned_params: Dict[str, Any] = {}

        if use_automl and not is_baseline and algo_name in ("random_forest", "xgboost"):
            tuned_est, tuned_params = _tune_with_optuna(
                algo_name, resolved_task, preprocessor, X_train, y_train, n_trials=optuna_trials
            )
            if tuned_est is not None:
                est = tuned_est

        pipe = Pipeline([("preprocess", preprocessor), ("model", est)])
        pipe.fit(X_train, y_train)

        y_train_pred = pipe.predict(X_train)
        y_test_pred = pipe.predict(X_test)

        if resolved_task == "classification":
            y_test_prob = pipe.predict_proba(X_test) if hasattr(pipe, "predict_proba") else None
            train_metrics = _evaluate_classification(y_train, y_train_pred)
            test_metrics = _evaluate_classification(y_test, y_test_pred, y_test_prob)
        else:
            train_metrics = _evaluate_regression(y_train, y_train_pred)
            test_metrics = _evaluate_regression(y_test, y_test_pred)

        # Save pipeline + optional label encoder classes
        model_path = artifact_dir / f"{algo_name}.joblib"
        bundle = {
            "pipeline": pipe,
            "feature_columns": feature_cols,
            "target_column": target_column,
            "task_type": resolved_task,
            "classes": label_encoder.classes_.tolist() if label_encoder is not None else None,
        }
        joblib.dump(bundle, model_path)
        sha = compute_file_sha256(model_path)

        explainability = (
            compute_global_explanations(pipe, X_test, y_test, resolved_task)
            if not is_baseline
            else {"method": "baseline", "feature_importance": []}
        )

        score_val = float(test_metrics[primary_metric])
        if is_baseline:
            baseline_score = score_val

        entry = {
            "algorithm": algo_name,
            "is_baseline": is_baseline,
            "artifact_path": str(model_path),
            "artifact_sha256": sha,
            "feature_columns": feature_cols,
            "hyperparameters": tuned_params or {k: str(v) for k, v in est.get_params().items()},
            "train_metrics": train_metrics,
            "test_metrics": test_metrics,
            "explainability": explainability,
        }
        trained_models.append(entry)

        if not is_baseline and score_val > best_metric_val:
            best_metric_val = score_val
            best_entry = entry

    if best_entry is None and trained_models:
        best_entry = trained_models[0]

    if progress_cb and not progress_cb(90, "Running independent verification checks..."):
        raise GenesisError("Job cancelled by user.")

    verification = check_data_and_model_verification(
        X_train=X_train,
        X_test=X_test,
        y_train=y_train,
        y_test=y_test,
        task_type=resolved_task,
        train_score=float(best_entry["train_metrics"][primary_metric]) if best_entry else 0.0,
        test_score=float(best_entry["test_metrics"][primary_metric]) if best_entry else 0.0,
        baseline_score=baseline_score,
        primary_metric=primary_metric,
    )

    return {
        "task_type": resolved_task,
        "primary_metric": primary_metric,
        "feature_columns": feature_cols,
        "ignored_identifiers": col_groups["ignored_identifiers"],
        "models": trained_models,
        "best_algorithm": best_entry["algorithm"] if best_entry else None,
        "verification": verification,
        "duration_ms": int((time.perf_counter() - t0) * 1000),
    }
