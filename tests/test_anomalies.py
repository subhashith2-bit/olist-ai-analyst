
import pandas as pd

from report.anomalies import (
    calculate_robust_zscore,
    detect_gmv_anomalies
)


def test_robust_zscore_normal_value():
    result = calculate_robust_zscore(
        115,
        [100, 105, 110, 115, 120]
    )

    assert result == 0.6745


def test_robust_zscore_high_value():
    result = calculate_robust_zscore(
        200,
        [100, 105, 110, 115, 120]
    )

    assert result > 3.5


def test_robust_zscore_zero_mad():
    result = calculate_robust_zscore(
        150,
        [100, 100, 100, 100, 100]
    )

    assert result is None

def test_detect_gmv_anomalies_records_baseline_metadata():

    monthly_kpis = pd.DataFrame({
        "month": pd.date_range(
            start="2017-01-01",
            periods=7,
            freq="MS"
        ),
        "gmv": [100, 110, 120, 130, 140, 150, 300],
        "low_volume": [False] * 7,
        "is_partial_month": [False] * 7
    })

    results = detect_gmv_anomalies(
        monthly_kpis,
        window=6,
        threshold=3.5
    )

    target = results[-1]

    assert target["month"] == pd.Timestamp("2017-07-01")

    assert target["baseline_months"] == [
        "2017-01",
        "2017-02",
        "2017-03",
        "2017-04",
        "2017-05",
        "2017-06"
    ]

    assert target["baseline_start"] == "2017-01"
    assert target["baseline_end"] == "2017-06"
    assert target["baseline_window"] == 6
    assert target["anomaly_threshold"] == 3.5
