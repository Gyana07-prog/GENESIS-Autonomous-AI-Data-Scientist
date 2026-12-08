"""Advanced Analytics: Time-Series Forecasting, Anomaly Detection, and AI Data Detective (Phase 15)."""

from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.core.exceptions import GenesisError


def run_forecasting(
    df: pd.DataFrame,
    date_column: str,
    target_column: str,
    horizon: int = 12,
) -> Dict[str, Any]:
    """Chronological time-series forecasting with naive baseline comparison."""
    if date_column not in df.columns or target_column not in df.columns:
        raise GenesisError("Specified date_column or target_column not found.")

    ts_df = df[[date_column, target_column]].copy()
    ts_df[date_column] = pd.to_datetime(ts_df[date_column], errors="coerce")
    ts_df[target_column] = pd.to_numeric(ts_df[target_column], errors="coerce")
    ts_df = ts_df.dropna().sort_values(date_column).reset_index(drop=True)

    if len(ts_df) < 12:
        raise GenesisError("At least 12 valid time-ordered observations are required for forecasting.")

    split_idx = max(8, int(len(ts_df) * 0.8))
    train_y = ts_df[target_column].iloc[:split_idx].values
    test_y = ts_df[target_column].iloc[split_idx:].values

    # Naive last-value baseline
    naive_pred = np.full(shape=len(test_y), fill_value=train_y[-1])
    baseline_mae = float(mean_absolute_error(test_y, naive_pred))
    baseline_rmse = float(np.sqrt(mean_squared_error(test_y, naive_pred)))

    # Holt-Winters / Exponential Smoothing with fallback to Ridge trend
    try:
        hw = ExponentialSmoothing(train_y, trend="add", initialization_method="estimated").fit()
        model_pred = hw.forecast(len(test_y))
        future_mean = hw.forecast(horizon)
        resid_std = float(np.std(train_y - hw.fittedvalues)) if len(train_y) > 2 else float(np.std(train_y) * 0.1)
        model_name = "holt_winters_exponential_smoothing"
    except Exception:
        t_train = np.arange(len(train_y)).reshape(-1, 1)
        t_test = np.arange(len(train_y), len(train_y) + len(test_y)).reshape(-1, 1)
        t_fut = np.arange(len(ts_df), len(ts_df) + horizon).reshape(-1, 1)
        reg = Ridge(alpha=1.0).fit(t_train, train_y)
        model_pred = reg.predict(t_test)
        future_mean = reg.predict(t_fut)
        resid_std = float(np.std(train_y - reg.predict(t_train)))
        model_name = "ridge_linear_trend"

    model_mae = float(mean_absolute_error(test_y, model_pred))
    model_rmse = float(np.sqrt(mean_squared_error(test_y, model_pred)))
    denom = np.where(np.abs(test_y) > 1e-8, np.abs(test_y), 1.0)
    mape = float(np.mean(np.abs((test_y - model_pred) / denom)) * 100)

    # Generate future timestamps
    last_dt = ts_df[date_column].iloc[-1]
    diffs = ts_df[date_column].diff().dropna()
    step = diffs.median() if len(diffs) > 0 else pd.Timedelta(days=1)
    future_dates = [(last_dt + step * (i + 1)).isoformat() for i in range(horizon)]

    forecast_points = [
        {
            "timestamp": future_dates[i],
            "forecast": round(float(future_mean[i]), 4),
            "lower_95": round(float(future_mean[i] - 1.96 * resid_std), 4),
            "upper_95": round(float(future_mean[i] + 1.96 * resid_std), 4),
        }
        for i in range(horizon)
    ]

    return {
        "model": model_name,
        "observations": int(len(ts_df)),
        "train_size": int(split_idx),
        "test_size": int(len(test_y)),
        "metrics": {
            "mae": round(model_mae, 4),
            "rmse": round(model_rmse, 4),
            "mape_pct": round(mape, 2),
            "baseline_mae": round(baseline_mae, 4),
            "baseline_rmse": round(baseline_rmse, 4),
        },
        "forecast": forecast_points,
    }


def run_anomaly_detection(df: pd.DataFrame, contamination: float = 0.05) -> Dict[str, Any]:
    """Detect anomalous rows using IsolationForest on numeric features."""
    num_df = df.select_dtypes(include=[np.number]).copy()
    if num_df.shape[1] == 0:
        raise GenesisError("No numeric columns available for anomaly detection.")

    num_df = num_df.fillna(num_df.median(numeric_only=True))
    iso = IsolationForest(contamination=min(max(contamination, 0.01), 0.25), random_state=42)
    preds = iso.fit_predict(num_df)
    scores = iso.decision_function(num_df)

    anomaly_indices = [int(i) for i, p in enumerate(preds) if p == -1]
    sample_anomalies = []
    for idx in anomaly_indices[:20]:
        row_dict = df.iloc[idx].astype(object).where(df.iloc[idx].notna(), None).to_dict()
        sample_anomalies.append({"row_index": idx, "anomaly_score": round(float(scores[idx]), 4), "record": row_dict})

    return {
        "total_rows": int(len(df)),
        "anomaly_count": len(anomaly_indices),
        "anomaly_pct": round((len(anomaly_indices) / max(len(df), 1)) * 100, 2),
        "features_used": [str(c) for c in num_df.columns],
        "sample_anomalies": sample_anomalies,
    }
