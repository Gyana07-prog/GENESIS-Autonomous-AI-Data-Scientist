"""Deterministic data understanding, schema detection, and transparent quality scoring."""

from typing import Any, Dict, List

import numpy as np
import pandas as pd


def _infer_semantic_type(series: pd.Series, total_rows: int) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_numeric_dtype(series):
        nunique = series.nunique(dropna=True)
        name_lower = str(series.name).lower()
        if total_rows > 20 and nunique == total_rows and ("id" in name_lower or name_lower.endswith("_key")):
            return "identifier"
        if nunique <= 2 and set(series.dropna().unique()).issubset({0, 1}):
            return "boolean"
        return "numeric"

    # Try datetime parsing on sample for object columns
    sample = series.dropna().astype(str).head(50)
    if len(sample) > 0:
        try:
            parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
            if parsed.notna().mean() > 0.85:
                return "datetime"
        except Exception:
            pass

    nunique = series.nunique(dropna=True)
    name_lower = str(series.name).lower()
    if total_rows > 20 and nunique / max(total_rows, 1) > 0.95 and ("id" in name_lower or "uuid" in name_lower):
        return "identifier"
    if nunique <= min(50, max(10, int(total_rows * 0.2))):
        return "categorical"
    return "text"


def profile_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    """Generate comprehensive column profiles, target candidates, and quality score."""
    row_count, col_count = int(df.shape[0]), int(df.shape[1])
    total_cells = max(row_count * col_count, 1)
    missing_cells = int(df.isna().sum().sum())
    duplicate_rows = int(df.duplicated().sum())

    columns_profile: List[Dict[str, Any]] = []
    potential_identifiers: List[str] = []
    target_candidates: List[Dict[str, Any]] = []
    quality_issues: List[str] = []

    outlier_ratio_sum = 0.0
    numeric_cols_count = 0

    for col in df.columns:
        s = df[col]
        semantic = _infer_semantic_type(s, row_count)
        missing_cnt = int(s.isna().sum())
        missing_pct = round((missing_cnt / max(row_count, 1)) * 100, 2)
        unique_cnt = int(s.nunique(dropna=True))

        col_info: Dict[str, Any] = {
            "name": str(col),
            "dtype": str(s.dtype),
            "semantic_type": semantic,
            "missing_count": missing_cnt,
            "missing_pct": missing_pct,
            "unique_count": unique_cnt,
            "sample_values": [
                None if pd.isna(v) else (v.item() if hasattr(v, "item") else str(v))
                for v in s.head(5).tolist()
            ],
        }

        if semantic == "identifier":
            potential_identifiers.append(str(col))

        if semantic == "numeric" and pd.api.types.is_numeric_dtype(s):
            numeric_cols_count += 1
            clean_s = s.dropna()
            if len(clean_s) > 0:
                q1 = float(clean_s.quantile(0.25))
                q3 = float(clean_s.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    outliers = int(((clean_s < (q1 - 1.5 * iqr)) | (clean_s > (q3 + 1.5 * iqr))).sum())
                else:
                    outliers = 0
                outlier_ratio_sum += outliers / max(len(clean_s), 1)
                col_info["stats"] = {
                    "min": round(float(clean_s.min()), 4),
                    "max": round(float(clean_s.max()), 4),
                    "mean": round(float(clean_s.mean()), 4),
                    "median": round(float(clean_s.median()), 4),
                    "std": round(float(clean_s.std(ddof=1)) if len(clean_s) > 1 else 0.0, 4),
                    "skew": round(float(clean_s.skew()) if len(clean_s) > 2 else 0.0, 4),
                    "outlier_count": outliers,
                }
        elif semantic in ("categorical", "boolean"):
            vc = s.dropna().astype(str).value_counts().head(10)
            col_info["top_values"] = [{"value": k, "count": int(v)} for k, v in vc.items()]

        if missing_pct > 20:
            quality_issues.append(f"Column '{col}' has {missing_pct}% missing values.")
        if unique_cnt <= 1 and row_count > 1:
            quality_issues.append(f"Column '{col}' is constant (<= 1 unique value).")

        # Heuristic target candidates
        if semantic != "identifier" and missing_pct < 40 and unique_cnt > 1:
            col_lower = str(col).lower()
            is_target_name = any(
                kw in col_lower
                for kw in ("target", "label", "churn", "price", "sales", "outcome", "y", "class", "status", "fraud")
            )
            if semantic in ("boolean", "categorical") and 2 <= unique_cnt <= 20:
                target_candidates.append({
                    "column": str(col),
                    "task_type": "classification",
                    "unique_values": unique_cnt,
                    "confidence": 0.9 if is_target_name else 0.6,
                })
            elif semantic == "numeric" and unique_cnt > 10:
                target_candidates.append({
                    "column": str(col),
                    "task_type": "regression",
                    "unique_values": unique_cnt,
                    "confidence": 0.85 if is_target_name else 0.45,
                })

        columns_profile.append(col_info)

    if duplicate_rows > 0:
        quality_issues.append(f"Dataset contains {duplicate_rows} duplicate rows.")

    # Transparent Data Quality Score (0-100)
    completeness_score = max(0.0, 100.0 * (1.0 - (missing_cells / total_cells)))
    uniqueness_score = max(0.0, 100.0 * (1.0 - (duplicate_rows / max(row_count, 1))))
    avg_outlier_ratio = outlier_ratio_sum / max(numeric_cols_count, 1)
    validity_score = max(0.0, 100.0 * (1.0 - min(avg_outlier_ratio * 2.0, 1.0)))
    constant_cols = sum(1 for c in columns_profile if c["unique_count"] <= 1)
    consistency_score = max(0.0, 100.0 * (1.0 - (constant_cols / max(col_count, 1))))

    overall_quality = round(
        0.40 * completeness_score
        + 0.25 * uniqueness_score
        + 0.20 * validity_score
        + 0.15 * consistency_score,
        2,
    )

    target_candidates.sort(key=lambda x: x["confidence"], reverse=True)

    return {
        "row_count": row_count,
        "column_count": col_count,
        "missing_cells": missing_cells,
        "missing_pct": round((missing_cells / total_cells) * 100, 2),
        "duplicate_rows": duplicate_rows,
        "potential_identifiers": potential_identifiers,
        "quality_score": overall_quality,
        "quality_breakdown": {
            "completeness": round(completeness_score, 2),
            "uniqueness": round(uniqueness_score, 2),
            "validity": round(validity_score, 2),
            "consistency": round(consistency_score, 2),
            "formula": "0.40*completeness + 0.25*uniqueness + 0.20*validity + 0.15*consistency",
        },
        "quality_issues": quality_issues,
        "target_candidates": target_candidates[:8],
        "columns": columns_profile,
    }
