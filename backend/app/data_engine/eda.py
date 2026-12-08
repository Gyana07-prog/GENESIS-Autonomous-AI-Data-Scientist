"""Exploratory Data Analysis (EDA) engine generating reproducible statistics and Plotly chart specs."""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def run_eda(df: pd.DataFrame, target_column: Optional[str] = None) -> Dict[str, Any]:
    """Compute descriptive stats, correlations, distributions, and Plotly-compatible charts."""
    numeric_cols = [
        c for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]
    cat_cols = [
        c for c in df.columns
        if (pd.api.types.is_bool_dtype(df[c]) or not pd.api.types.is_numeric_dtype(df[c]))
        and df[c].nunique(dropna=True) <= 30
    ]

    # 1. Correlation matrix for numeric columns
    correlation_matrix: Dict[str, Any] = {"columns": [], "values": []}
    top_correlations: List[Dict[str, Any]] = []
    if len(numeric_cols) >= 2:
        corr_df = df[numeric_cols].corr(numeric_only=True).fillna(0.0).round(4)
        correlation_matrix = {
            "columns": [str(c) for c in corr_df.columns],
            "values": corr_df.values.tolist(),
        }
        pairs = []
        cols = list(corr_df.columns)
        for i in range(len(cols)):
            for j in range(i + 1, len(cols)):
                val = float(corr_df.iloc[i, j])
                pairs.append({"col_a": str(cols[i]), "col_b": str(cols[j]), "correlation": round(val, 4)})
        pairs.sort(key=lambda x: abs(x["correlation"]), reverse=True)
        top_correlations = pairs[:10]

    # 2. Numeric distributions (histograms)
    charts: List[Dict[str, Any]] = []
    if correlation_matrix["columns"]:
        charts.append({
            "id": "correlation_heatmap",
            "title": "Numeric Feature Correlation Heatmap",
            "type": "heatmap",
            "data": correlation_matrix,
        })

    for col in numeric_cols[:6]:
        clean = df[col].dropna()
        if len(clean) == 0:
            continue
        counts, bin_edges = np.histogram(clean, bins=min(20, max(5, int(np.sqrt(len(clean))))))
        charts.append({
            "id": f"hist_{col}",
            "title": f"Distribution of {col}",
            "type": "histogram",
            "column": str(col),
            "bins": [round(float(b), 4) for b in bin_edges],
            "counts": [int(c) for c in counts],
        })

    # 3. Categorical bar charts
    for col in cat_cols[:6]:
        vc = df[col].fillna("Missing").astype(str).value_counts().head(12)
        charts.append({
            "id": f"bar_{col}",
            "title": f"Category Counts: {col}",
            "type": "bar",
            "column": str(col),
            "labels": list(vc.index),
            "values": [int(v) for v in vc.values],
        })

    # 4. Missingness summary chart
    missing_counts = df.isna().sum()
    missing_nonzero = missing_counts[missing_counts > 0]
    if len(missing_nonzero) > 0:
        charts.append({
            "id": "missing_values",
            "title": "Missing Values by Column",
            "type": "bar",
            "labels": [str(k) for k in missing_nonzero.index],
            "values": [int(v) for v in missing_nonzero.values],
        })

    # 5. Target relationship summary if target provided
    target_insights: List[str] = []
    if target_column and target_column in df.columns:
        if pd.api.types.is_numeric_dtype(df[target_column]) and len(numeric_cols) >= 2:
            target_corr = (
                df[numeric_cols]
                .corr(numeric_only=True)[target_column]
                .drop(labels=[target_column], errors="ignore")
                .dropna()
                .sort_values(key=lambda s: s.abs(), ascending=False)
            )
            for feat, val in target_corr.head(5).items():
                target_insights.append(
                    f"Numeric feature '{feat}' has Pearson correlation {val:.3f} with '{target_column}'."
                )
        else:
            vc = df[target_column].value_counts(normalize=True).head(5)
            dist_str = ", ".join(f"{k}: {v*100:.1f}%" for k, v in vc.items())
            target_insights.append(f"Target '{target_column}' class balance: {dist_str}.")

    return {
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
        "numeric_columns": [str(c) for c in numeric_cols],
        "categorical_columns": [str(c) for c in cat_cols],
        "top_correlations": top_correlations,
        "target_insights": target_insights,
        "charts": charts,
    }
