
from report import make_report
from report.metrics import SERVING_DB
import pytest


def test_run_report_without_llm(monkeypatch, tmp_path):
    if not SERVING_DB.exists():
        pytest.skip("Serving database is unavailable in CI environment")

    # Use test configuration without calling Gemini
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

    # Replace the real configuration loader during this test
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

    # Check that both report files were generated
    assert (tmp_path / "test_report.md").exists()
    assert (tmp_path / "test_report.json").exists()
