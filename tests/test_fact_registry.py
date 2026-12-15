
import pandas as pd

from report.narrative import build_gmv_anomaly_fact_registry


def test_fact_registry_structure():
    anomaly = {
        "month": pd.Timestamp("2017-11-01"),
        "gmv": 1153364.20,
        "historical_median": 606341.88,
        "robust_zscore": 5.48
    }

    category_comparison = pd.DataFrame([
        {
            "category": "electronics",
            "gmv_change": 1000.00,
            "contribution_pct": 60.00
        }
    ])

    state_comparison = pd.DataFrame([
        {
            "state": "SP",
            "gmv_change": 1500.00,
            "contribution_pct": 75.00
        }
    ])

    registry = build_gmv_anomaly_fact_registry(
        anomaly,
        category_comparison,
        state_comparison
    )

    assert len(registry) == 7

    fact_ids = [fact["fact_id"] for fact in registry]

    assert len(fact_ids) == len(set(fact_ids))

    gmv_fact = registry[0]

    assert gmv_fact["fact_id"] == "GMV_001"
    assert gmv_fact["name"] == "delivered_gmv"
    assert gmv_fact["value"] == 1153364.20
    assert gmv_fact["unit"] == "BRL"
    assert gmv_fact["period"] == "2017-11"
    assert gmv_fact["source_table"] == "monthly_kpis"
    assert gmv_fact["source_query_id"] == "Q_MONTHLY_KPI_GMV"

    category_fact = next(
        fact for fact in registry
        if fact["name"] == "category_gmv_change"
    )

    assert category_fact["entity"] == "electronics"
    assert category_fact["value"] == 1000.00
    assert category_fact["comparison_period"] == "2017-10"

    state_fact = next(
        fact for fact in registry
        if fact["name"] == "state_gmv_change"
    )

    assert state_fact["entity"] == "SP"
    assert state_fact["value"] == 1500.00


def test_fact_registry_handles_empty_comparisons():
    anomaly = {
        "month": pd.Timestamp("2017-11-01"),
        "gmv": 1153364.20,
        "historical_median": 606341.88,
        "robust_zscore": 5.48
    }

    registry = build_gmv_anomaly_fact_registry(
        anomaly,
        pd.DataFrame(columns=[
            "category", "gmv_change", "contribution_pct"
        ]),
        pd.DataFrame(columns=[
            "state", "gmv_change", "contribution_pct"
        ])
    )

    assert len(registry) == 3


def test_fact_registry_handles_missing_contributions():
    anomaly = {
        "month": pd.Timestamp("2017-11-01"),
        "gmv": 1000.00,
        "historical_median": 500.00,
        "robust_zscore": 5.48
    }

    category_comparison = pd.DataFrame([
        {
            "category": "electronics",
            "gmv_change": 0.00,
            "contribution_pct": None
        }
    ])

    state_comparison = pd.DataFrame([
        {
            "state": "SP",
            "gmv_change": 0.00,
            "contribution_pct": None
        }
    ])

    registry = build_gmv_anomaly_fact_registry(
        anomaly,
        category_comparison,
        state_comparison
    )

    missing_values = [
        fact for fact in registry
        if fact["unit"] == "percent"
    ]

    assert len(missing_values) == 2
    assert all(fact["value"] is None for fact in missing_values)
