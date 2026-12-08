"""Explainable AI (XAI) engine using SHAP and model-native attributions (Agent 10)."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.pipeline import Pipeline


def _get_feature_names(preprocessor, raw_columns: List[str]) -> List[str]:
    try:
        names = preprocessor.get_feature_names_out()
        return [str(n).replace("num__", "").replace("cat__", "") for n in names]
    except Exception:
        return [str(c) for c in raw_columns]


def compute_global_explanations(
    pipeline: Pipeline,
    X_test: pd.DataFrame,
    y_test: pd.Series,
    task_type: str,
) -> Dict[str, Any]:
    """Compute global feature importance using SHAP when supported, with permutation fallback."""
    if task_type == "clustering" or len(X_test) == 0:
        return {
            "method": "none",
            "feature_importance": [],
            "note": "Global feature importance is not computed for unsupervised clustering.",
        }

    preprocessor = pipeline.named_steps.get("preprocess")
    model = pipeline.named_steps.get("model")
    feature_names = _get_feature_names(preprocessor, list(X_test.columns))

    X_sample = X_test.head(min(150, len(X_test)))
    y_sample = y_test.head(len(X_sample))

    importances: List[Dict[str, Any]] = []
    method_used = "permutation_importance"

    # Try SHAP TreeExplainer / LinearExplainer on transformed features
    try:
        import shap

        X_trans = pipeline[:-1].transform(X_sample)
        if hasattr(model, "feature_importances_"):
            explainer = shap.TreeExplainer(model)
            shap_vals = explainer.shap_values(X_trans)
            if isinstance(shap_vals, list):
                vals = np.mean([np.abs(sv).mean(axis=0) for sv in shap_vals], axis=0)
            elif getattr(shap_vals, "ndim", 2) == 3:
                vals = np.abs(shap_vals).mean(axis=(0, 2))
            else:
                vals = np.abs(shap_vals).mean(axis=0)
            method_used = "shap_tree_explainer"
        elif hasattr(model, "coef_"):
            explainer = shap.LinearExplainer(model, X_trans)
            shap_vals = explainer.shap_values(X_trans)
            if getattr(shap_vals, "ndim", 2) == 3:
                vals = np.abs(shap_vals).mean(axis=(0, 2))
            else:
                vals = np.abs(shap_vals).mean(axis=0)
            method_used = "shap_linear_explainer"
        else:
            vals = None

        if vals is not None:
            for idx, score in enumerate(vals):
                fname = feature_names[idx] if idx < len(feature_names) else f"feature_{idx}"
                importances.append({"feature": fname, "importance": round(float(score), 6)})
    except Exception:
        importances = []

    # Fallback to permutation importance on raw X_sample
    if not importances:
        try:
            perm = permutation_importance(pipeline, X_sample, y_sample, n_repeats=5, random_state=42)
            raw_cols = list(X_sample.columns)
            for idx, score in enumerate(perm.importances_mean):
                importances.append({"feature": str(raw_cols[idx]), "importance": round(float(max(0.0, score)), 6)})
            method_used = "permutation_importance"
        except Exception:
            importances = []

    importances.sort(key=lambda x: x["importance"], reverse=True)
    top_features = importances[:15]
    summary = (
        f"Top drivers of model predictions ({method_used}): "
        + ", ".join(f"{f['feature']} ({f['importance']:.4f})" for f in top_features[:5])
        if top_features
        else "Feature importance unavailable for this model."
    )

    return {
        "method": method_used,
        "feature_importance": top_features,
        "plain_language_summary": summary,
        "causation_disclaimer": "Feature importance measures predictive contribution to this model and does not establish causation.",
    }
