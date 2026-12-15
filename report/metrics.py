
import duckdb
from pathlib import Path
import pandas as pd

from report.anomalies import (
    compare_segment_gmv,
    select_top_contributors
)


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVING_DB = PROJECT_ROOT / "olist_serving.duckdb"


def load_report_data():
    """Load analytics tables required for automated reporting."""

    if not SERVING_DB.exists():
        raise FileNotFoundError(
            f"Serving database not found: {SERVING_DB}"
        )

    con = duckdb.connect(str(SERVING_DB), read_only=True)

    try:
        monthly_kpis = con.sql("""
            SELECT *
            FROM monthly_kpis
            ORDER BY month
        """).df()

        monthly_category = con.sql("""
            SELECT *
            FROM monthly_category_gmv
            ORDER BY month, category_gmv DESC
        """).df()

        monthly_state = con.sql("""
            SELECT *
            FROM monthly_state_gmv
            ORDER BY month, state_gmv DESC
        """).df()

    finally:
        con.close()

    return monthly_kpis, monthly_category, monthly_state


def build_monthly_kpi_snapshot(monthly_kpis, as_of_month):
    """Build current KPI snapshot and period comparisons."""

    df = monthly_kpis.copy()
    df["month"] = pd.to_datetime(df["month"])

    as_of_month = (
        pd.Timestamp(as_of_month)
        .to_period("M")
        .to_timestamp()
    )

    current_rows = df[df["month"] == as_of_month]

    if current_rows.empty:
        raise ValueError(
            f"Month {as_of_month:%Y-%m} not found."
        )

    if len(current_rows) > 1:
        raise ValueError(
            f"Duplicate KPI rows for {as_of_month:%Y-%m}."
        )

    current = current_rows.iloc[0]

    previous_month = as_of_month - pd.DateOffset(months=1)
    year_ago_month = as_of_month - pd.DateOffset(years=1)

    previous_rows = df[df["month"] == previous_month]
    year_ago_rows = df[df["month"] == year_ago_month]

    trailing_start = as_of_month - pd.DateOffset(months=3)

    trailing = df[
        (df["month"] >= trailing_start)
        & (df["month"] < as_of_month)
        & (~df["low_volume"])
        & (~df["is_partial_month"])
    ].sort_values("month")

    metrics = [
        "orders",
        "delivered_orders",
        "gmv",
        "aov",
        "new_customers",
        "returning_customer_orders",
        "cancellation_rate",
        "late_rate",
        "average_review_score"
    ]

    def extract_values(row):
        values = {}

        for metric in metrics:
            value = row[metric]

            if (
                metric in ["aov", "late_rate"]
                and row["delivered_orders"] == 0
            ):
                value = None

            elif (
                metric == "average_review_score"
                and (pd.isna(value) or value == 0)
            ):
                value = None

            elif pd.isna(value):
                value = None

            else:
                value = (
                    float(value)
                    if metric in [
                        "gmv",
                        "aov",
                        "cancellation_rate",
                        "late_rate",
                        "average_review_score"
                    ]
                    else int(value)
                )

            values[metric] = value

        return values

    current_values = extract_values(current)

    def compare_period(baseline_values):
        comparison = {}

        rate_metrics = [
            "cancellation_rate",
            "late_rate"
        ]

        point_metrics = [
            "average_review_score"
        ]

        for metric in metrics:
            current_value = current_values[metric]
            baseline_value = baseline_values[metric]

            if metric in rate_metrics:
                comparison[metric] = {
                    "baseline": baseline_value,
                    "change_percentage_points": (
                        (current_value - baseline_value) * 100
                        if current_value is not None
                        and baseline_value is not None
                        else None
                    )
                }

            elif metric in point_metrics:
                comparison[metric] = {
                    "baseline": baseline_value,
                    "change_points": (
                        current_value - baseline_value
                        if current_value is not None
                        and baseline_value is not None
                        else None
                    )
                }

            else:
                change = (
                    current_value - baseline_value
                    if current_value is not None
                    and baseline_value is not None
                    else None
                )

                comparison[metric] = {
                    "baseline": baseline_value,
                    "change": change,
                    "change_pct": (
                        change / baseline_value * 100
                        if change is not None
                        and baseline_value != 0
                        else None
                    )
                }

        return comparison

    previous_values = (
        extract_values(previous_rows.iloc[0])
        if not previous_rows.empty else None
    )

    year_ago_values = (
        extract_values(year_ago_rows.iloc[0])
        if (
            not year_ago_rows.empty
            and year_ago_rows.iloc[0]["orders"] > 0
        )
        else None
    )

    trailing_averages = {}

    for metric in metrics:

        if trailing.empty:
            trailing_averages[metric] = None
            continue

        if metric in ["aov", "late_rate"]:
            values = trailing.loc[
                trailing["delivered_orders"] > 0,
                metric
            ].dropna().astype(float)

        elif metric == "average_review_score":
            values = trailing.loc[
                trailing[metric] > 0,
                metric
            ].dropna().astype(float)

        else:
            values = trailing[metric].dropna().astype(float)

        trailing_averages[metric] = (
            float(values.mean())
            if not values.empty else None
        )

    trailing_comparison = compare_period(trailing_averages)

    decomposition = None

    if not previous_rows.empty:
        decomposition = calculate_volume_aov_decomposition(
            previous_rows.iloc[0],
            current
        )

    return {
        "as_of": as_of_month.strftime("%Y-%m"),

        "current": current_values,

        "comparisons": {
            "previous_month": (
                compare_period(previous_values)
                if previous_values is not None else None
            ),

            "same_month_last_year": (
                compare_period(year_ago_values)
                if year_ago_values is not None else None
            ),

            "trailing_3_month_average": trailing_comparison
        },

        "trailing_months_used": (
            trailing["month"].dt.strftime("%Y-%m").tolist()
        ),

        "volume_aov_decomposition": decomposition,

        "low_volume": bool(current["low_volume"]),
        "is_partial_month": bool(current["is_partial_month"])
    }


def calculate_volume_aov_decomposition(
    previous_month_row,
    current_month_row
):
    """Decompose delivered GMV change into volume and AOV effects."""

    required = [
        "delivered_orders",
        "aov",
        "gmv"
    ]

    for metric in required:
        if pd.isna(previous_month_row[metric]):
            return None

        if pd.isna(current_month_row[metric]):
            return None

    orders_0 = previous_month_row["delivered_orders"]
    orders_1 = current_month_row["delivered_orders"]

    aov_0 = previous_month_row["aov"]
    aov_1 = current_month_row["aov"]

    if orders_0 == 0 or orders_1 == 0:
        return None

    volume_effect = (
        (orders_1 - orders_0)
        * (aov_1 + aov_0) / 2
    )

    aov_effect = (
        (aov_1 - aov_0)
        * (orders_1 + orders_0) / 2
    )

    actual_gmv_change = (
        current_month_row["gmv"]
        - previous_month_row["gmv"]
    )

    decomposed_change = volume_effect + aov_effect

    return {
        "volume_effect": round(float(volume_effect), 2),
        "aov_effect": round(float(aov_effect), 2),
        "actual_gmv_change": round(float(actual_gmv_change), 2),
        "decomposed_gmv_change": round(float(decomposed_change), 2),
        "reconciliation_difference": round(
            float(actual_gmv_change - decomposed_change), 2
        )
    }


def build_monthly_report_facts(
    monthly_kpis,
    monthly_category,
    monthly_state,
    as_of_month
):
    """Combine monthly KPIs, segment contributors and data notes."""

    snapshot = build_monthly_kpi_snapshot(
        monthly_kpis,
        as_of_month
    )

    current_month = pd.Timestamp(snapshot["as_of"])
    previous_month = current_month - pd.DateOffset(months=1)

    kpi_months = pd.to_datetime(monthly_kpis["month"])

    if previous_month in set(kpi_months):

        category_comparison = compare_segment_gmv(
            monthly_category,
            "category",
            "category_gmv",
            previous_month,
            current_month
        )

        state_comparison = compare_segment_gmv(
            monthly_state,
            "state",
            "state_gmv",
            previous_month,
            current_month
        )

        top_categories = select_top_contributors(
            category_comparison
        )

        top_states = select_top_contributors(
            state_comparison
        )

        category_total_change = float(
            category_comparison["gmv_change"].sum()
        )

        state_total_change = float(
            state_comparison["gmv_change"].sum()
        )

        category_state_reconcile = (
            abs(category_total_change - state_total_change) < 0.01
        )

    else:
        category_comparison = pd.DataFrame()
        state_comparison = pd.DataFrame()
        top_categories = pd.DataFrame()
        top_states = pd.DataFrame()

        category_total_change = None
        state_total_change = None
        category_state_reconcile = None

    return {
        "kpi_snapshot": snapshot,

        "comparison_month": previous_month.strftime("%Y-%m"),

        "category_contributors": top_categories.to_dict("records"),
        "state_contributors": top_states.to_dict("records"),

        "category_total_gmv_change": category_total_change,
        "state_total_gmv_change": state_total_change,
        "category_state_reconcile": category_state_reconcile,

        "data_notes": {
            "low_volume": snapshot["low_volume"],
            "partial_month": snapshot["is_partial_month"],
            "trailing_months_used": snapshot["trailing_months_used"]
        }
    }
