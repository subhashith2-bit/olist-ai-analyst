
import pytest

from report.provenance.registry import (
    PROVENANCE_REGISTRY,
    get_provenance
)


def test_all_provenance_ids_are_registered():
    expected_ids = {
        "Q_MONTHLY_KPI_GMV",
        "Q_MONTHLY_CATEGORY_GMV",
        "Q_MONTHLY_STATE_GMV",
        "PY_ROBUST_ANOMALY_V1",
        "PY_SEGMENT_GMV_COMPARISON_V1"
    }

    assert set(PROVENANCE_REGISTRY.keys()) == expected_ids


def test_provenance_lookup_returns_correct_metadata():
    result = get_provenance("Q_MONTHLY_KPI_GMV")

    assert result["type"] == "sql"
    assert result["source_file"] == "src/build_analytics.py"
    assert result["source_table"] == "monthly_kpis"


def test_python_provenance_lookup():
    result = get_provenance("PY_ROBUST_ANOMALY_V1")

    assert result["type"] == "python"
    assert result["function"] == "calculate_robust_zscore"


def test_unknown_provenance_id_raises_error():
    with pytest.raises(KeyError):
        get_provenance("UNKNOWN_ID")
