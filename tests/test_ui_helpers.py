"""Tests for app/ui_helpers.py. Run from the project root:  pytest tests/test_ui_helpers.py"""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))

import ui_helpers as h  # noqa: E402

SAMPLES = ROOT / "reports" / "samples"


# ---------------------------------------------------------------- formatting
def test_format_brl_matches_report_style():
    assert h.format_brl(1153364.2) == "R$ 1.153.364,20"
    assert h.format_brl(0) == "R$ 0,00"
    assert h.format_brl(None) == "N/A"
    assert h.format_brl(float("nan")) == "N/A"


def test_format_pct_expects_fractions():
    assert h.format_pct(0.0619) == "6.19%"
    assert h.format_pct(None) == "N/A"


def test_humanize_keeps_acronyms():
    assert h.humanize("delivered_gmv") == "Delivered GMV"
    assert h.humanize("delivered_gmv", capitalize=False) == "delivered GMV"
    assert h.humanize("repeat_customer_pct") == "Repeat customer %"


def test_is_money_column():
    assert h.is_money_column("gmv")
    assert h.is_money_column("lifetime_gmv")
    assert h.is_money_column("Average Order Value")
    assert not h.is_money_column("orders")
    assert not h.is_money_column("customer_state")


# ------------------------------------------------------------------ headline
def test_headline_single_value():
    df = pd.DataFrame({"delivered_gmv": [15419773.75]})
    assert h.make_headline(df) == "Delivered GMV: R$ 15.419.773,75"


def test_headline_is_computed_from_data_and_never_invents():
    df = pd.DataFrame({
        "month": pd.to_datetime(["2017-10-01", "2017-11-01", "2017-12-01"]),
        "delivered_gmv": [751117.01, 1153364.20, 843000.0],
    })
    text = h.make_headline(df)
    assert "3 rows returned" in text
    assert "Nov 2017" in text and "R$ 1.153.364,20" in text


def test_headline_empty_and_all_nan():
    assert h.make_headline(pd.DataFrame({"a": []})) == "The query returned no rows."
    df = pd.DataFrame({"state": ["SP", "RJ"], "v": [float("nan"), float("nan")]})
    assert "2 rows returned" in h.make_headline(df)   # must not raise


# --------------------------------------------------------------------- chart
def test_chart_time_series_is_a_line():
    df = pd.DataFrame({"month": pd.to_datetime(["2017-01-01", "2017-02-01"]), "gmv": [1.0, 2.0]})
    assert h.pick_chart(df) == {"kind": "line", "x": "month", "y": "gmv"}


def test_chart_text_months_are_detected_as_time():
    df = pd.DataFrame({"month": ["2017-01-01", "2017-02-01"], "orders": [10, 20]})
    assert h.pick_chart(df)["kind"] == "line"


def test_chart_categories_are_bars():
    df = pd.DataFrame({"product_category_name": ["a", "b", "c"], "sales": [3.0, 2.0, 1.0]})
    assert h.pick_chart(df) == {"kind": "bar", "x": "product_category_name", "y": "sales"}


def test_chart_year_like_integer_column_is_the_label():
    df = pd.DataFrame({"year": [2016, 2017, 2018], "delivered_gmv": [1.0, 2.0, 3.0]})
    assert h.pick_chart(df) == {"kind": "bar", "x": "year", "y": "delivered_gmv"}


def test_chart_skips_ids_ranks_single_rows_and_long_lists():
    assert h.pick_chart(pd.DataFrame({"gmv": [1.0]})) is None
    assert h.pick_chart(pd.DataFrame({"a": ["x", "y"], "rank": [1, 2]})) is None
    many = pd.DataFrame({"c": [str(i) for i in range(60)], "v": range(60)})
    assert h.pick_chart(many) is None
    assert h.pick_chart(None) is None


# ----------------------------------------------------------- monthly helpers
def _monthly():
    return pd.DataFrame({
        "month": ["2016-09-01", "2017-10-01", "2017-11-01", "2018-08-01", "2018-09-01"],
        "is_partial_month": [True, False, False, False, False],
        "low_volume": [True, False, False, False, True],
    })


def test_reportable_months_excludes_partial_and_low_volume():
    got = h.reportable_months(_monthly())
    assert list(got["month"].dt.strftime("%Y-%m")) == ["2017-10", "2017-11", "2018-08"]


def test_excluded_months_lists_reasons():
    got = h.excluded_months(_monthly())
    assert [(m.strftime("%Y-%m"), r) for m, r in got] == [
        ("2016-09", "partial month"), ("2018-09", "under 100 orders")]


def test_reportable_months_survives_missing_flag_columns():
    df = pd.DataFrame({"month": ["2017-01-01", "2017-02-01"]})
    assert len(h.reportable_months(df)) == 2


# ------------------------------------------------------------------ failures
def test_prose_reply_is_a_clarification_not_sql():
    for text in ("With revenue, do you mean delivered GMV or item sales?",
                 "Select the metric you want me to use.",
                 "Which definition of revenue should I use?"):
        assert not h.looks_like_sql(text), text
        f = h.describe_failure("REJECTED", "SQL parsing failed", text)
        assert f["kind"] == "clarify" and f["sql"] is None


def test_real_sql_is_recognised():
    assert h.looks_like_sql("SELECT month, gmv FROM monthly_kpis")
    assert h.looks_like_sql("```sql\nWITH x AS (SELECT 1) SELECT * FROM x\n```")
    assert h.looks_like_sql("-- note\nSELECT a FROM t")


def test_blocked_query_keeps_sql_and_reason():
    f = h.describe_failure("REJECTED", "Table not allowed: raw_orders",
                           "SELECT * FROM raw_orders")
    assert f["kind"] == "blocked" and "raw_orders" in f["body"] and f["sql"]


def test_llm_failure_never_leaks_the_raw_error():
    f = h.describe_failure("LLM_FAILED", "429 RESOURCE_EXHAUSTED key=AIza-secret", None)
    assert "AIza" not in f["body"] and "AIza" not in f["title"] and f["kind"] == "service"


def test_shorten_error_strips_paths_and_length():
    msg = "Binder Error: no column\nLINE 1: SELECT x\nC:\\Users\\me\\olist\\file.duckdb"
    assert h.shorten_error(msg) == "Binder Error: no column"
    assert "<path>" in h.shorten_error("failed at C:\\Users\\me\\proj\\a.py now")
    assert len(h.shorten_error("x" * 1000)) <= 240


# -------------------------------------------------------------------- limits
BASE = dict(now=1000.0, session_count=0, last_ts=0.0, global_count=0)


def test_limits_allow_normal_question():
    assert h.check_live_allowed("How many orders?", **BASE) == (True, "")


def test_limits_each_rule():
    assert h.check_live_allowed("   ", **BASE)[0] is False
    assert h.check_live_allowed("x" * 501, **BASE)[0] is False
    assert h.check_live_allowed("q", **{**BASE, "session_count": 10})[0] is False
    ok, msg = h.check_live_allowed("q", **{**BASE, "last_ts": 995.0})
    assert not ok and "6 more seconds" in msg
    assert h.check_live_allowed("q", **{**BASE, "global_count": 100})[0] is False
    assert h.check_live_allowed("q", **{**BASE, "last_ts": 989.0})[0] is True  # cooldown over


# ------------------------------------------------------------------- reports
def test_parse_report_label():
    assert h.parse_report_label("november_2017") == "November 2017"


@pytest.mark.skipif(not (SAMPLES / "november_2017.json").exists(), reason="sample report not present")
def test_november_sample_kpis_and_anomaly():
    data = json.loads((SAMPLES / "november_2017.json").read_text(encoding="utf-8"))
    rows = {r["label"]: r for r in h.report_kpi_rows(data["monthly_facts"]["kpi_snapshot"])}
    assert rows["Delivered GMV"]["value"] == "R$ 1.153.364,20"
    assert rows["Delivered GMV"]["delta"] == "+53.55%"
    assert rows["Delivered orders"]["value"] == "7,289"
    assert rows["Late delivery rate"]["value"] == "12.40%"
    assert rows["Late delivery rate"]["delta_color"] == "inverse"
    assert h.anomaly_months_from_report(data) == [pd.Timestamp("2017-11-01")]


@pytest.mark.skipif(not (SAMPLES / "september_2018.json").exists(), reason="sample report not present")
def test_september_sample_handles_missing_values():
    data = json.loads((SAMPLES / "september_2018.json").read_text(encoding="utf-8"))
    rows = {r["label"]: r for r in h.report_kpi_rows(data["monthly_facts"]["kpi_snapshot"])}
    assert rows["Average order value"]["value"] == "N/A"
    assert rows["Late delivery rate"]["value"] == "N/A"
    assert rows["Late delivery rate"]["delta"] is None
    assert h.anomaly_months_from_report(data) == []
