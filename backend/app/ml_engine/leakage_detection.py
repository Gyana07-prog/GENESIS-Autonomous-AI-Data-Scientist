"""Verification & leakage detection engine (Agent 09)."""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def check_data_and_model_verification(
    X_train: pd.DataFrame,
    X_test: pd.DataFrame,
    y_train: pd.Series,
    y_test: pd.Series,
    task_type: str,
    train_score: float,
    test_score: float,
    baseline_score: float,
    primary_metric: str,
) -> Dict[str, Any]:
    """Run independent heuristic checks for leakage, duplicates, imbalance, and overfitting."""
    findings: List[Dict[str, Any]] = []
    status = "passed"

    # 1. Check duplicate rows across train/test split
    if len(X_train) > 0 and len(X_test) > 0:
        train_hashes = set(pd.util.hash_pandas_object(X_train, index=False).tolist())
        test_hashes = pd.util.hash_pandas_object(X_test, index=False).tolist()
        overlap = sum(1 for h in test_hashes if h in train_hashes)
        if overlap > 0:
            status = "warning"
            findings.append({
                "check": "train_test_overlap",
                "severity": "warning",
                "message": f"Detected {overlap} test row(s) with identical feature values in training set.",
                "recommendation": "Deduplicate dataset before splitting or use group-aware splitting.",
            })

    # 2. Check suspiciously high feature-target correlation (potential target leakage)
    if task_type in ("classification", "regression"):
        y_num = pd.to_numeric(y_train, errors="coerce")
        if y_num.notna().sum() > 10:
            for col in X_train.columns:
                if pd.api.types.is_numeric_dtype(X_train[col]):
                    x_num = pd.to_numeric(X_train[col], errors="coerce")
                    valid = x_num.notna() & y_num.notna()
                    if valid.sum() > 10 and x_num[valid].std() > 0 and y_num[valid].std() > 0:
                        corr = float(abs(x_num[valid].corr(y_num[valid])))
                        if corr >= 0.95:
                            status = "flagged"
                            findings.append({
                                "check": "potential_target_leakage",
                                "severity": "critical",
                                "column": str(col),
                                "correlation": round(corr, 4),
                                "message": f"Feature '{col}' has |correlation|={corr:.3f} with target, indicating possible data leakage.",
                                "recommendation": f"Inspect '{col}' and exclude it if it is derived from the target or future information.",
                            })

    # 3. Check class imbalance for classification
    if task_type == "classification":
        vc = y_train.value_counts(normalize=True)
        if len(vc) >= 2 and float(vc.min()) < 0.15:
            if status == "passed":
                status = "warning"
            findings.append({
                "check": "class_imbalance",
                "severity": "warning",
                "minority_ratio": round(float(vc.min()), 4),
                "message": f"Class imbalance detected: minority class represents {vc.min()*100:.1f}% of training samples.",
                "recommendation": "Use PR-AUC, F1-score, and class_weight='balanced' rather than accuracy alone.",
            })

    # 4. Overfitting / underfitting check (for higher-is-better metrics like f1, accuracy, r2, roc_auc)
    higher_is_better = primary_metric not in ("mae", "mse", "rmse")
    if higher_is_better:
        gap = train_score - test_score
        if gap > 0.15:
            if status == "passed":
                status = "warning"
            findings.append({
                "check": "overfitting_risk",
                "severity": "warning",
                "train_score": round(train_score, 4),
                "test_score": round(test_score, 4),
                "message": f"Train {primary_metric} ({train_score:.3f}) exceeds test ({test_score:.3f}) by {gap:.3f}.",
                "recommendation": "Increase regularization, reduce tree depth, or gather more training samples.",
            })
        if test_score <= baseline_score + 0.01 and test_score < 0.6:
            if status == "passed":
                status = "warning"
            findings.append({
                "check": "underfitting_or_weak_signal",
                "severity": "warning",
                "test_score": round(test_score, 4),
                "baseline_score": round(baseline_score, 4),
                "message": f"Model test {primary_metric} ({test_score:.3f}) barely improves over baseline ({baseline_score:.3f}).",
                "recommendation": "Engineer stronger features, try non-linear models, or verify label quality.",
            })

    if not findings:
        findings.append({
            "check": "all_heuristic_checks",
            "severity": "info",
            "message": "No obvious leakage, split overlap, or severe overfitting detected.",
            "recommendation": "Heuristic verification passed; continue monitoring on unseen production data.",
        })

    return {
        "verification_status": status,
        "disclaimer": "Heuristic verification checks identify common analytical risks and do not constitute a formal guarantee of correctness.",
        "findings": findings,
    }
