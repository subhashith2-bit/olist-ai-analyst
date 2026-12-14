
from report import make_report
from report.metrics import SERVING_DB

import pytest
import json
import pandas as pd


def test_run_report_without_llm(monkeypatch, tmp_path):

    if not SERVING_DB.exists():
        pytest.skip("Serving database is unavailable in CI environment")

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

    result = make_report.run_report()

    assert result is not None
    assert result["anomaly"] is not None
    assert result["facts"]["gmv"] > 0
    assert result["narrative_source"] == "template"
    assert isinstance(result["narrative"], str)
    assert len(result["narrative"]) > 0

    assert (tmp_path / "test_report.md").exists()
    assert (tmp_path / "test_report.json").exists()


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

    result = make_report.run_report()

    assert result is not None
    assert result["anomaly"] is None
    assert result["facts"] == {}
    assert result["narrative_source"] == "template"

    markdown_path = tmp_path / "no_anomaly_report.md"

    assert markdown_path.exists()

    markdown_content = markdown_path.read_text(
        encoding="utf-8"
    )

    assert "No significant GMV anomalies" in markdown_content

    json_path = tmp_path / "no_anomaly_report.json"

    assert json_path.exists()

    with open(json_path, "r", encoding="utf-8") as file:
        json_data = json.load(file)

    assert json_data["anomaly"] is None
    assert json_data["facts"] == {}
    assert json_data["narrative_source"] == "template"
    assert json_data["as_of"] == "2018-09"
