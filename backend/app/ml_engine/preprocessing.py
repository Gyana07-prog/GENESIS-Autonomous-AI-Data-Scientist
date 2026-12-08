"""Leakage-free Scikit-learn preprocessing & feature engineering pipeline builder."""

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.feature_selection import SelectKBest, f_classif, f_regression, mutual_info_classif
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, RobustScaler, StandardScaler


def extract_datetime_features(df: pd.DataFrame, datetime_cols: List[str]) -> pd.DataFrame:
    """Expand datetime columns into year, month, day, dayofweek without fitting state."""
    out = df.copy()
    for col in datetime_cols:
        if col in out.columns:
            dt = pd.to_datetime(out[col], errors="coerce")
            out[f"{col}_year"] = dt.dt.year.fillna(0).astype(int)
            out[f"{col}_month"] = dt.dt.month.fillna(0).astype(int)
            out[f"{col}_day"] = dt.dt.day.fillna(0).astype(int)
            out[f"{col}_dayofweek"] = dt.dt.dayofweek.fillna(0).astype(int)
            out = out.drop(columns=[col])
    return out


def identify_feature_columns(
    df: pd.DataFrame,
    target_column: Optional[str] = None,
    drop_columns: Optional[List[str]] = None,
) -> Dict[str, List[str]]:
    """Classify columns into numeric, categorical, datetime, and ignored identifier columns."""
    ignored = set(drop_columns or [])
    if target_column:
        ignored.add(target_column)

    numeric_cols: List[str] = []
    categorical_cols: List[str] = []
    datetime_cols: List[str] = []
    identifier_cols: List[str] = []

    n_rows = max(len(df), 1)
    for col in df.columns:
        if col in ignored:
            continue
        s = df[col]
        col_lower = str(col).lower()
        if pd.api.types.is_bool_dtype(s):
            categorical_cols.append(str(col))
        elif pd.api.types.is_datetime64_any_dtype(s):
            datetime_cols.append(str(col))
        elif pd.api.types.is_numeric_dtype(s):
            if n_rows > 20 and s.nunique(dropna=True) == n_rows and ("id" in col_lower or col_lower.endswith("_key")):
                identifier_cols.append(str(col))
            else:
                numeric_cols.append(str(col))
        else:
            nunique = s.nunique(dropna=True)
            if n_rows > 20 and nunique / n_rows > 0.95 and ("id" in col_lower or "uuid" in col_lower):
                identifier_cols.append(str(col))
            elif nunique <= 50:
                categorical_cols.append(str(col))
            else:
                identifier_cols.append(str(col))

    return {
        "numeric": numeric_cols,
        "categorical": categorical_cols,
        "datetime": datetime_cols,
        "ignored_identifiers": identifier_cols,
    }


def build_preprocessor(
    numeric_cols: List[str],
    categorical_cols: List[str],
    scaler_type: str = "standard",
    feature_selection_k: Optional[int] = None,
    task_type: str = "classification",
    pca_components: Optional[int] = None,
) -> Pipeline:
    """Build an unfitted Scikit-learn preprocessing + optional feature selection pipeline."""
    scaler = RobustScaler() if scaler_type == "robust" else StandardScaler()

    transformers = []
    if numeric_cols:
        num_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", scaler),
        ])
        transformers.append(("num", num_pipe, numeric_cols))

    if categorical_cols:
        cat_pipe = Pipeline([
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("encoder", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ])
        transformers.append(("cat", cat_pipe, categorical_cols))

    col_transformer = ColumnTransformer(transformers=transformers, remainder="drop")
    steps: List[Tuple[str, object]] = [("preprocess", col_transformer)]

    if feature_selection_k and feature_selection_k > 0:
        score_fn = f_classif if task_type == "classification" else f_regression
        steps.append(("select", SelectKBest(score_func=score_fn, k=feature_selection_k)))

    if pca_components and pca_components > 0:
        steps.append(("pca", PCA(n_components=pca_components, random_state=42)))

    return Pipeline(steps)
