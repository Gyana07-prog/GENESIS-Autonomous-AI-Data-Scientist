"""Deterministic data cleaning engine with preview & non-destructive versioning."""

from typing import Any, Dict, List, Tuple

import pandas as pd

from app.core.exceptions import GenesisError


def apply_cleaning_operations(
    df: pd.DataFrame,
    operations: List[Dict[str, Any]],
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Apply a list of validated cleaning operations to a copy of df and return summary."""
    cleaned = df.copy()
    initial_rows, initial_cols = int(cleaned.shape[0]), int(cleaned.shape[1])
    initial_missing = int(cleaned.isna().sum().sum())
    applied_steps: List[Dict[str, Any]] = []

    for op in operations:
        op_type = op.get("type")
        params = op.get("params", {})

        if op_type == "drop_duplicates":
            before = len(cleaned)
            subset = params.get("columns") or None
            cleaned = cleaned.drop_duplicates(subset=subset).reset_index(drop=True)
            applied_steps.append({"type": op_type, "rows_removed": before - len(cleaned)})

        elif op_type == "impute_missing":
            strategy = params.get("strategy", "median")
            cols = params.get("columns") or list(cleaned.columns)
            fill_value = params.get("fill_value")
            imputed_count = 0

            if strategy == "drop_rows":
                before = len(cleaned)
                cleaned = cleaned.dropna(subset=[c for c in cols if c in cleaned.columns]).reset_index(drop=True)
                applied_steps.append({"type": op_type, "strategy": strategy, "rows_removed": before - len(cleaned)})
                continue

            for col in cols:
                if col not in cleaned.columns:
                    continue
                na_cnt = int(cleaned[col].isna().sum())
                if na_cnt == 0:
                    continue
                is_num = pd.api.types.is_numeric_dtype(cleaned[col]) and not pd.api.types.is_bool_dtype(cleaned[col])
                if strategy == "mean" and is_num:
                    cleaned[col] = cleaned[col].fillna(cleaned[col].mean())
                elif strategy == "median" and is_num:
                    cleaned[col] = cleaned[col].fillna(cleaned[col].median())
                elif strategy == "mode":
                    mode_vals = cleaned[col].mode(dropna=True)
                    if len(mode_vals) > 0:
                        cleaned[col] = cleaned[col].fillna(mode_vals.iloc[0])
                elif strategy == "constant" and fill_value is not None:
                    cleaned[col] = cleaned[col].fillna(fill_value)
                else:
                    # Safe fallback for non-numeric with mean/median requested
                    mode_vals = cleaned[col].mode(dropna=True)
                    if len(mode_vals) > 0:
                        cleaned[col] = cleaned[col].fillna(mode_vals.iloc[0])
                imputed_count += na_cnt
            applied_steps.append({"type": op_type, "strategy": strategy, "cells_imputed": imputed_count})

        elif op_type == "drop_columns":
            cols = [c for c in params.get("columns", []) if c in cleaned.columns]
            cleaned = cleaned.drop(columns=cols)
            applied_steps.append({"type": op_type, "columns_dropped": cols})

        elif op_type == "clip_outliers":
            cols = params.get("columns") or [
                c for c in cleaned.columns
                if pd.api.types.is_numeric_dtype(cleaned[c]) and not pd.api.types.is_bool_dtype(cleaned[c])
            ]
            factor = float(params.get("iqr_factor", 1.5))
            clipped_cols: List[str] = []
            for col in cols:
                if col in cleaned.columns and pd.api.types.is_numeric_dtype(cleaned[col]) and not pd.api.types.is_bool_dtype(cleaned[col]):
                    q1 = cleaned[col].quantile(0.25)
                    q3 = cleaned[col].quantile(0.75)
                    iqr = q3 - q1
                    if iqr > 0:
                        lower = q1 - factor * iqr
                        upper = q3 + factor * iqr
                        if pd.api.types.is_integer_dtype(cleaned[col]):
                            lower = int(round(float(lower)))
                            upper = int(round(float(upper)))
                        cleaned[col] = cleaned[col].clip(lower=lower, upper=upper)
                        clipped_cols.append(col)
            applied_steps.append({"type": op_type, "columns_clipped": clipped_cols})

        elif op_type == "standardize_categories":
            cols = params.get("columns") or [
                c for c in cleaned.columns if cleaned[c].dtype == "object" or str(cleaned[c].dtype) == "string"
            ]
            case = params.get("case", "strip")
            for col in cols:
                if col in cleaned.columns:
                    s = cleaned[col].astype("string").str.strip()
                    if case == "lower":
                        s = s.str.lower()
                    elif case == "title":
                        s = s.str.title()
                    cleaned[col] = s.astype(object).where(s.notna(), None)
            applied_steps.append({"type": op_type, "columns_standardized": cols})

        elif op_type == "cast_type":
            col = params.get("column")
            target_type = params.get("target_type")
            if col not in cleaned.columns:
                raise GenesisError(f"Column '{col}' not found for type casting.")
            if target_type == "numeric":
                cleaned[col] = pd.to_numeric(cleaned[col], errors="coerce")
            elif target_type == "datetime":
                cleaned[col] = pd.to_datetime(cleaned[col], errors="coerce")
            elif target_type == "string":
                cleaned[col] = cleaned[col].astype(str)
            elif target_type == "boolean":
                cleaned[col] = cleaned[col].astype(bool)
            else:
                raise GenesisError(f"Unsupported cast target_type '{target_type}'.")
            applied_steps.append({"type": op_type, "column": col, "target_type": target_type})
        else:
            raise GenesisError(f"Unsupported cleaning operation '{op_type}'.")

    summary = {
        "rows_before": initial_rows,
        "rows_after": int(cleaned.shape[0]),
        "columns_before": initial_cols,
        "columns_after": int(cleaned.shape[1]),
        "missing_before": initial_missing,
        "missing_after": int(cleaned.isna().sum().sum()),
        "steps": applied_steps,
    }
    return cleaned, summary
