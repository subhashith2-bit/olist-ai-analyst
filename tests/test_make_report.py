
import json

import pandas as pd
import pytest

from report import make_report
from report.metrics import SERVING_DB


def test_run_report_without_llm(monkeypatch, tmp_path):

    if not SERVING_DB.exists():
        pytest.skip(
            "Serving database is unavailable in CI environment"
        )

    test_config = {
        "anomaly": {
            "window": 6,
            "threshold": 3.5
        },
        "report": {
            "output_dir": str(tmp_path),
            "markdown_filename": "test_report.md",
            "json_filename": "test_report.json"
        },
        "llm": {
            "enabled": False
        }
    }

    monkeypatch.setattr(
        make_report,
        "load_config",
        lambda: test_config
    )

    # Explicitly select November 2017 because it is
    # the month containing the validated GMV anomaly.
    result = make_report.run_report(
        requested_month="2017-11"
    )

    assert result is not None
    assert result["as_of"] == "2017-11"

    assert result["anomaly"] is not None
    assert result["anomaly_facts"]["gmv"] > 0

    assert result["narrative_source"] == "template"

    assert isinstance(result["narrative"], str)
    assert len(result["narrative"]) > 0

    # Monthly report structure
    assert "monthly_facts" in result

    snapshot = result["monthly_facts"]["kpi_snapshot"]

    assert snapshot["as_of"] == "2017-11"
    assert snapshot["current"]["gmv"] > 0

    # Anomaly metadata
    assert result["anomaly_metadata"]["baseline_window"] == 6

    # Output files
    assert (tmp_path / "test_report.md").exists()
    assert (tmp_path / "test_report.json").exists()

    # JSON structure
    with open(
        tmp_path / "test_report.json",
        "r",
        encoding="utf-8"
    ) as file:
        json_data = json.load(file)

    assert json_data["as_of"] == "2017-11"
    assert json_data["anomaly"] is not None
    assert json_data["monthly_facts"]["kpi_snapshot"]["as_of"] == "2017-11"


def test_run_report_without_anomalies(monkeypatch, tmp_path):

    test_config = {
        "anomaly": {
            "window": 6,
            "threshold": 3.5
        },
        "report": {
            "output_dir": str(tmp_path),
            "markdown_filename": "no_anomaly_report.md",
            "json_filename": "no_anomaly_report.json"
        },
        "llm": {
            "enabled": False
        }
    }

    monkeypatch.setattr(
        make_report,
        "load_config",
        lambda: test_config
    )

    monthly_kpis = pd.DataFrame({
        "month": pd.to_datetime([
            "2018-08-01",
            "2018-09-01"
        ]),
        "is_partial_month": [False, False]
    })

    monkeypatch.setattr(
        make_report,
        "load_report_data",
        lambda: (
            monthly_kpis,
            pd.DataFrame(),
            pd.DataFrame()
        )
    )

    monkeypatch.setattr(
        make_report,
        "detect_gmv_anomalies",
        lambda *args, **kwargs: []
    )

    # Mock the metrics layer so this test focuses on
    # the no-anomaly report-generation path.
    monthly_facts = {
        "kpi_snapshot": {
            "as_of": "2018-09",
            "current": {
                "orders": 16,
                "delivered_orders": 0,
                "gmv": 0.0,
                "aov": None,
                "new_customers": 5,
                "returning_customer_orders": 11,
                "cancellation_rate": 0.9375,
                "late_rate": None,
                "average_review_score": 1.8
            },
            "comparisons": {
                "previous_month": None,
                "same_month_last_year": None,
                "trailing_3_month_average": {}
            },
            "trailing_months_used": [],
            "volume_aov_decomposition": None,
            "low_volume": True,
            "is_partial_month": False
        },
        "comparison_month": "2018-08",
        "category_contributors": [],
        "state_contributors": [],
        "category_total_gmv_change": None,
        "state_total_gmv_change": None,
        "category_state_reconcile": None,
        "data_notes": {
            "low_volume": True,
            "partial_month": False,
            "trailing_months_used": []
        }
    }

    monkeypatch.setattr(
        make_report,
        "build_monthly_report_facts",
        lambda *args, **kwargs: monthly_facts
    )

    result = make_report.run_report()

    assert result is not None
    assert result["as_of"] == "2018-09"

    assert result["anomaly"] is None
    assert result["anomaly_facts"] is None
    assert result["narrative_source"] == "template"

    assert "monthly_facts" in result

    # Markdown validation
    markdown_path = tmp_path / "no_anomaly_report.md"

    assert markdown_path.exists()

    markdown_content = markdown_path.read_text(
        encoding="utf-8"
    )

    assert "No significant GMV anomaly was detected" in markdown_content
    assert "Low-volume warning" in markdown_content

    # JSON validation
    json_path = tmp_path / "no_anomaly_report.json"

    assert json_path.exists()

    with open(
        json_path,
        "r",
        encoding="utf-8"
    ) as file:
        json_data = json.load(file)

    assert json_data["anomaly"] is None
    assert json_data["anomaly_facts"] is None
    assert json_data["narrative_source"] == "template"
    assert json_data["as_of"] == "2018-09"

    assert json_data["monthly_facts"]["kpi_snapshot"]["low_volume"] is True
