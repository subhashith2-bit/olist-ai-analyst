
from report.anomalies import calculate_robust_zscore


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
