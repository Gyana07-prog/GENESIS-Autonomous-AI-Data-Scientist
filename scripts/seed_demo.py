"""Generate 5 labeled synthetic sample datasets in sample_datasets/ for testing and demonstration."""

from pathlib import Path

import numpy as np
import pandas as pd

OUT_DIR = Path(__file__).resolve().parents[1] / "sample_datasets"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def generate_all() -> None:
    rng = np.random.default_rng(42)

    # 1. Customer Churn Prediction
    n = 300
    tenure = rng.integers(1, 72, n)
    monthly_spend = np.round(rng.uniform(25, 220, n), 2)
    support_calls = rng.integers(0, 8, n)
    contract = rng.choice(["month-to-month", "one-year", "two-year"], n, p=[0.5, 0.3, 0.2])
    churn_prob = 1 / (1 + np.exp(-(0.02 * monthly_spend - 0.06 * tenure + 0.45 * support_calls - 1.5)))
    churn = (rng.uniform(0, 1, n) < churn_prob).astype(int)
    pd.DataFrame({
        "customer_id": [f"CUST_{i:04d}" for i in range(n)],
        "tenure_months": tenure,
        "monthly_spend": monthly_spend,
        "support_calls": support_calls,
        "contract_type": contract,
        "churn": churn,
    }).to_csv(OUT_DIR / "customer_churn.csv", index=False)

    # 2. House Price Prediction
    sqft = rng.integers(750, 4200, n)
    bedrooms = rng.integers(1, 6, n)
    age_years = rng.integers(0, 60, n)
    neighborhood = rng.choice(["downtown", "suburb", "waterfront"], n)
    loc_bonus = np.where(neighborhood == "waterfront", 120000, np.where(neighborhood == "downtown", 60000, 0))
    price = np.round(80000 + sqft * 185 + bedrooms * 15000 - age_years * 1200 + loc_bonus + rng.normal(0, 18000, n), 0)
    pd.DataFrame({
        "property_id": [f"PROP_{i:04d}" for i in range(n)],
        "sqft": sqft,
        "bedrooms": bedrooms,
        "age_years": age_years,
        "neighborhood": neighborhood,
        "price": price,
    }).to_csv(OUT_DIR / "house_prices.csv", index=False)

    # 3. Retail Sales Forecasting
    days = 120
    dates = pd.date_range("2025-01-01", periods=days, freq="D")
    trend = np.arange(days) * 2.5
    seasonality = 35 * np.sin(2 * np.pi * np.arange(days) / 7)
    sales = np.round(500 + trend + seasonality + rng.normal(0, 15, days), 2)
    pd.DataFrame({
        "date": dates.astype(str),
        "promo_active": rng.choice([0, 1], days, p=[0.8, 0.2]),
        "sales": sales,
    }).to_csv(OUT_DIR / "retail_sales_forecast.csv", index=False)

    # 4. Customer Segmentation (Clustering)
    c1 = rng.normal([25, 30], [5, 8], (80, 2))
    c2 = rng.normal([65, 85], [7, 10], (80, 2))
    c3 = rng.normal([45, 55], [6, 7], (80, 2))
    pts = np.vstack([c1, c2, c3])
    pd.DataFrame({
        "annual_income_k": np.round(pts[:, 0], 1),
        "spending_score": np.round(np.clip(pts[:, 1], 1, 100), 1),
        "visits_per_year": rng.integers(2, 40, len(pts)),
    }).to_csv(OUT_DIR / "customer_segmentation.csv", index=False)

    # 5. Data Quality & Leakage Demo (missing values, duplicates, outliers, deliberate leakage)
    demo = pd.DataFrame({
        "record_id": [f"REC_{i:04d}" for i in range(150)],
        "feature_a": np.round(rng.normal(50, 10, 150), 2),
        "feature_b": np.round(rng.uniform(0, 100, 150), 2),
        "segment": rng.choice(["A", "B", " B ", "a"], 150),
        "target": rng.choice([0, 1], 150, p=[0.85, 0.15]),
    })
    demo["leaked_target_copy"] = demo["target"] * 1.0 + rng.normal(0, 0.001, 150)
    demo.loc[0:9, "feature_a"] = np.nan
    demo.loc[10, "feature_b"] = 9999.0  # outlier
    demo = pd.concat([demo, demo.iloc[0:5]], ignore_index=True)  # duplicates
    demo.to_csv(OUT_DIR / "data_quality_leakage_demo.csv", index=False)
    print(f"Generated 5 sample datasets in {OUT_DIR}")


if __name__ == "__main__":
    generate_all()
