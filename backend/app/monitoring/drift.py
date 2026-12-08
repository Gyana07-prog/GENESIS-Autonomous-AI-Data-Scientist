"""MLOps Drift Detection & Self-Healing Monitoring Engine (Phase 17)."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp


def compute_psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Compute Population Stability Index (PSI) between reference and current arrays."""
    if len(expected) < 5 or len(actual) < 5:
        return 0.0
    quantiles = np.linspace(0, 100, bins + 1)
    breaks = np.unique(np.percentile(expected, quantiles))
    if len(breaks) < 2:
        return 0.0
    exp_counts, _ = np.histogram(expected, bins=breaks)
    act_counts, _ = np.histogram(actual, bins=breaks)
    exp_pct = np.clip(exp_counts / max(len(expected), 1), 1e-4, None)
    act_pct = np.clip(act_counts / max(len(actual), 1), 1e-4, None)
    psi = np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct))
    return round(float(psi), 4)


def detect_data_drift(reference_df: pd.DataFrame, current_df: pd.DataFrame) -> Dict[str, Any]:
    """Compare numeric feature distributions using KS-test and PSI."""
    drifted_features: List[Dict[str, Any]] = []
    feature_reports: List[Dict[str, Any]] = []

    common_numeric = [
        c for c in reference_df.columns
        if c in current_df.columns
        and pd.api.types.is_numeric_dtype(reference_df[c])
        and pd.api.types.is_numeric_dtype(current_df[c])
    ]

    for col in common_numeric:
        ref_vals = reference_df[col].dropna().to_numpy(dtype=float)
        cur_vals = current_df[col].dropna().to_numpy(dtype=float)
        if len(ref_vals) < 5 or len(cur_vals) < 5:
            continue

        ks_stat, p_val = ks_2samp(ref_vals, cur_vals)
        psi = compute_psi(ref_vals, cur_vals)
        is_drifted = bool(p_val < 0.05 or psi >= 0.2)

        entry = {
            "feature": str(col),
            "ks_statistic": round(float(ks_stat), 4),
            "p_value": round(float(p_val), 4),
            "psi": psi,
            "drifted": is_drifted,
        }
        feature_reports.append(entry)
        if is_drifted:
            drifted_features.append(entry)

    drift_ratio = len(drifted_features) / max(len(feature_reports), 1)
    overall_status = "critical" if drift_ratio >= 0.4 else ("warning" if drifted_features else "healthy")

    return {
        "overall_status": overall_status,
        "features_checked": len(feature_reports),
        "drifted_count": len(drifted_features),
        "retraining_recommended": bool(drifted_features),
        "feature_reports": feature_reports,
    }
