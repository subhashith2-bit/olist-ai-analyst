
import argparse
import json
import pandas as pd

from pathlib import Path

from report.config import load_config

from report.metrics import (
    load_report_data,
    build_monthly_report_facts
)

from report.anomalies import (
    detect_gmv_anomalies,
    compare_segment_gmv
)

from report.narrative import (
    build_gmv_anomaly_facts,
    build_gmv_anomaly_fact_registry,
    generate_narrative
)


# --------------------------------------------------
# 1. REPORTING MONTH
# --------------------------------------------------

def get_as_of_month(monthly_kpis, requested_month=None):
    """
    Return the reporting month.

    Default: latest complete month.
    Override: user-provided YYYY-MM.
    """

    monthly_kpis = monthly_kpis.copy()
    monthly_kpis["month"] = pd.to_datetime(monthly_kpis["month"])

    if requested_month is None:

        complete_months = monthly_kpis[
            ~monthly_kpis["is_partial_month"]
        ]

        if complete_months.empty:
            raise ValueError(
                "No complete months found in monthly_kpis."
            )

        return complete_months["month"].max()

    try:
        if (
            len(requested_month) != 7
            or requested_month[4] != "-"
        ):
            raise ValueError

        as_of_month = pd.to_datetime(
            requested_month,
            format="%Y-%m",
            errors="raise"
        )

    except (ValueError, TypeError):
        raise ValueError(
            "Invalid --as-of value. Use YYYY-MM, "
            "for example 2017-11."
        )

    matching_month = monthly_kpis[
        monthly_kpis["month"] == as_of_month
    ]

    if matching_month.empty:
        raise ValueError(
            f"Month {requested_month} does not exist in the dataset."
        )

    if bool(matching_month.iloc[0]["is_partial_month"]):
        raise ValueError(
            f"Month {requested_month} is a partial month."
        )

    return as_of_month


# --------------------------------------------------
# 2. FORMATTING HELPERS
# --------------------------------------------------

def format_currency(value):
    """Format Brazilian reais using Brazilian number notation."""

    if value is None or pd.isna(value):
        return "N/A"

    formatted = f"{abs(float(value)):,.2f}"
    formatted = (
        formatted
        .replace(",", "X")
        .replace(".", ",")
        .replace("X", ".")
    )

    sign = "-" if float(value) < 0 else ""

    return f"{sign}R$ {formatted}"


def format_number(value):
    if value is None or pd.isna(value):
        return "N/A"

    return f"{value:,.2f}" if isinstance(value, float) else f"{value:,}"


def format_percentage(value):
    if value is None or pd.isna(value):
        return "N/A"

    return f"{float(value) * 100:.2f}%"


def format_metric_value(metric, value):

    if value is None or pd.isna(value):
        return "N/A"

    if metric in ["gmv", "aov"]:
        return format_currency(value)

    if metric in ["cancellation_rate", "late_rate"]:
        return format_percentage(value)

    if metric == "average_review_score":
        return f"{value:.2f}/5"

    return format_number(value)


def format_comparison(metric, comparison):
    """Format a comparison without mixing percentages and points."""

    if comparison is None:
        return "N/A"

    if metric in ["cancellation_rate", "late_rate"]:

        change = comparison.get("change_percentage_points")

        if change is None:
            return "N/A"

        return f"{change:+.2f} pp"

    if metric == "average_review_score":

        change = comparison.get("change_points")

        if change is None:
            return "N/A"

        return f"{change:+.2f} points"

    change = comparison.get("change")
    change_pct = comparison.get("change_pct")

    if change is None:
        return "N/A"

    if metric in ["gmv", "aov"]:
        change_text = format_currency(change)
    else:
        change_text = format_number(change)

    if change_pct is None:
        return change_text

    return f"{change_text} ({change_pct:+.2f}%)"


# --------------------------------------------------
# 3. BUILD KPI TABLE
# --------------------------------------------------

def build_kpi_table(snapshot):

    current = snapshot["current"]
    comparisons = snapshot["comparisons"]

    metric_labels = {
        "orders": "Total orders",
        "delivered_orders": "Delivered orders",
        "gmv": "Delivered GMV",
        "aov": "Average order value",
        "new_customers": "New customers",
        "returning_customer_orders": "Returning customer orders",
        "cancellation_rate": "Cancellation rate",
        "late_rate": "Late delivery rate",
        "average_review_score": "Average review score"
    }

    rows = []

    for metric, label in metric_labels.items():

        previous = comparisons["previous_month"]
        year_ago = comparisons["same_month_last_year"]
        trailing = comparisons["trailing_3_month_average"]

        previous_comparison = (
            previous.get(metric) if previous else None
        )

        year_comparison = (
            year_ago.get(metric) if year_ago else None
        )

        trailing_comparison = trailing.get(metric)

        previous_baseline = (
            previous_comparison.get("baseline")
            if previous_comparison else None
        )

        year_baseline = (
            year_comparison.get("baseline")
            if year_comparison else None
        )

        trailing_baseline = (
            trailing_comparison.get("baseline")
            if trailing_comparison else None
        )

        rows.append({
            "label": label,
            "current": format_metric_value(
                metric, current[metric]
            ),
            "previous": format_metric_value(
                metric, previous_baseline
            ),
            "mom_change": format_comparison(
                metric, previous_comparison
            ),
            "year_ago": format_metric_value(
                metric, year_baseline
            ),
            "yoy_change": format_comparison(
                metric, year_comparison
            ),
            "trailing_average": format_metric_value(
                metric, trailing_baseline
            )
        })

    return rows


# --------------------------------------------------
# 4. BUILD CONTRIBUTOR SECTIONS
# --------------------------------------------------

def build_contributor_section(
    contributors,
    segment_name,
    total_change
):

    if not contributors:
        return f"No {segment_name} comparison available."

    lines = []

    direction = (
        "increase"
        if total_change is not None and total_change > 0
        else "decline"
    )

    lines.append(
        f"Top {segment_name} contributors to the GMV {direction}:"
    )

    lines.append("")
    lines.append(
        f"| {segment_name.title()} | GMV change | Share of total change |"
    )
    lines.append("|---|---:|---:|")

    for item in contributors:

        name = item[segment_name]

        change = format_currency(item["gmv_change"])

        contribution = item.get("contribution_pct")

        contribution_text = (
            f"{contribution:.2f}%"
            if contribution is not None
            else "N/A"
        )

        lines.append(
            f"| {name} | {change} | {contribution_text} |"
        )

    return "\n".join(lines)


# --------------------------------------------------
# 5. BUILD MONTHLY KPI REPORT
# --------------------------------------------------

def build_monthly_markdown(
    report_result,
    config
):

    facts = report_result["monthly_facts"]
    snapshot = facts["kpi_snapshot"]

    as_of = report_result["as_of"]

    rows = build_kpi_table(snapshot)

    lines = []

    lines.append(f"# Monthly Business Performance Report — {as_of}")
    lines.append("")

    lines.append(
        "## 1. Executive Overview"
    )

    lines.append("")

    lines.append(
        f"- Total orders: **{format_number(snapshot['current']['orders'])}**"
    )

    lines.append(
        f"- Delivered orders: **{format_number(snapshot['current']['delivered_orders'])}**"
    )

    lines.append(
        f"- Delivered GMV: **{format_currency(snapshot['current']['gmv'])}**"
    )

    lines.append(
        f"- Average order value: **{format_currency(snapshot['current']['aov'])}**"
    )

    lines.append("")

    # Data warnings

    if snapshot["is_partial_month"]:
        lines.append(
            "> **Data warning:** This is a partial month. "
            "Comparisons may not be representative."
        )
        lines.append("")

    if snapshot["low_volume"]:
        lines.append(
            "> **Low-volume warning:** This month contains fewer "
            "than 100 orders. Large percentage changes should be "
            "interpreted cautiously."
        )
        lines.append("")

    if snapshot["current"]["delivered_orders"] == 0:
        lines.append(
            "> **Important:** No delivered orders were recorded. "
            "Delivered GMV and AOV should not be interpreted as "
            "normal business performance for this month."
        )
        lines.append("")

    # KPI table

    lines.append("## 2. Monthly KPI Scorecard")
    lines.append("")

    lines.append(
        "| KPI | Current | Previous month | MoM change | "
        "Same month last year | YoY change | Trailing average |"
    )

    lines.append(
        "|---|---:|---:|---:|---:|---:|---:|"
    )

    for row in rows:
        lines.append(
            f"| {row['label']} "
            f"| {row['current']} "
            f"| {row['previous']} "
            f"| {row['mom_change']} "
            f"| {row['year_ago']} "
            f"| {row['yoy_change']} "
            f"| {row['trailing_average']} |"
        )

    lines.append("")

    lines.append(
        "The trailing average uses the eligible months listed "
        "in the data notes. It is an arithmetic average of "
        "monthly values, not a pooled rate."
    )

    lines.append("")

    # Volume / AOV decomposition

    lines.append("## 3. Delivered GMV Change Decomposition")
    lines.append("")

    decomposition = snapshot["volume_aov_decomposition"]

    if decomposition is None:

        lines.append(
            "Volume/AOV decomposition is unavailable because "
            "one of the comparison months has no delivered orders "
            "or missing required values."
        )

    else:

        lines.append(
            f"- Volume effect: **{format_currency(decomposition['volume_effect'])}**"
        )

        lines.append(
            f"- AOV effect: **{format_currency(decomposition['aov_effect'])}**"
        )

        lines.append(
            f"- Actual GMV change: **{format_currency(decomposition['actual_gmv_change'])}**"
        )

        lines.append(
            f"- Reconciliation difference: **{format_currency(decomposition['reconciliation_difference'])}**"
        )

        lines.append("")

        lines.append(
            "The decomposition separates the delivered GMV change "
            "into order-volume and average-order-value effects."
        )

    lines.append("")

    # Category and state contributors

    lines.append("## 4. Category Performance")
    lines.append("")

    lines.append(
        build_contributor_section(
            facts["category_contributors"],
            "category",
            facts["category_total_gmv_change"]
        )
    )

    lines.append("")

    lines.append("## 5. Geographic Performance")
    lines.append("")

    lines.append(
        build_contributor_section(
            facts["state_contributors"],
            "state",
            facts["state_total_gmv_change"]
        )
    )

    lines.append("")

    # Reconciliation

    lines.append("## 6. Segment Reconciliation")
    lines.append("")

    if facts["category_state_reconcile"] is True:

        lines.append(
            "Category-level and state-level GMV changes reconcile "
            "with each other within the 0.01 R$ tolerance."
        )

    elif facts["category_state_reconcile"] is False:

        lines.append(
            "**Warning:** Category and state GMV changes do not reconcile."
        )

    else:

        lines.append(
            "Segment reconciliation is unavailable for this month."
        )

    lines.append("")

    # Anomaly

    lines.append("## 7. Anomaly Detection")
    lines.append("")

    anomaly = report_result["anomaly"]

    if anomaly is None:

        lines.append(
            f"No significant GMV anomaly was detected for {as_of} "
            "under the configured detection rules."
        )

    else:

        lines.append(
            f"**Anomaly detected for {as_of}.**"
        )

        lines.append("")

        lines.append(
            f"- Delivered GMV: {format_currency(anomaly['gmv'])}"
        )

        lines.append(
            f"- Historical median: {format_currency(anomaly['historical_median'])}"
        )

        lines.append(
            f"- Robust Z-score: {anomaly['robust_zscore']:.2f}"
        )

        lines.append(
            f"- Baseline window: {anomaly['baseline_start']} "
            f"to {anomaly['baseline_end']}"
        )

        lines.append(
            f"- Baseline months: {anomaly['baseline_window']}"
        )

        lines.append(
            f"- Detection threshold: {anomaly['anomaly_threshold']}"
        )

        if report_result.get("anomaly_narrative"):

            lines.append("")
            lines.append("### Anomaly Interpretation")
            lines.append("")
            lines.append(report_result["anomaly_narrative"])

    lines.append("")

    # Data notes

    lines.append("## 8. Data Notes")
    lines.append("")

    lines.append(
        f"- Reporting month: {as_of}"
    )

    lines.append(
        f"- Low-volume month: {snapshot['low_volume']}"
    )

    lines.append(
        f"- Partial month: {snapshot['is_partial_month']}"
    )

    trailing_months = snapshot["trailing_months_used"]

    lines.append(
        f"- Eligible trailing months: "
        f"{', '.join(trailing_months) if trailing_months else 'None'}"
    )

    lines.append(
        "- Returning customer orders represent orders placed "
        "after a customer's first recorded order; they are not "
        "a count of distinct returning customers."
    )

    lines.append(
        "- GMV represents delivered order item value plus freight."
    )

    lines.append("")

    lines.append("---")
    lines.append(
        "*Generated automatically from the Olist analytics serving database.*"
    )

    return "\n".join(lines)


# --------------------------------------------------
# 6. SAVE MARKDOWN REPORT
# --------------------------------------------------

def save_markdown_report(report_result, config):

    project_root = Path(__file__).resolve().parent.parent

    reports_dir = project_root / config["report"]["output_dir"]
    reports_dir.mkdir(parents=True, exist_ok=True)

    report_path = (
        reports_dir / config["report"]["markdown_filename"]
    )

    with open(report_path, "w", encoding="utf-8") as file:
        file.write(report_result["narrative"])

    print("Markdown report saved:", report_path)

    return report_path


# --------------------------------------------------
# 7. SAVE JSON REPORT
# --------------------------------------------------

def save_json_report(report_result, config):

    project_root = Path(__file__).resolve().parent.parent

    reports_dir = project_root / config["report"]["output_dir"]
    reports_dir.mkdir(parents=True, exist_ok=True)

    report_path = (
        reports_dir / config["report"]["json_filename"]
    )

    report_data = {
        "as_of": report_result["as_of"],
        "monthly_facts": report_result["monthly_facts"],
        "anomaly": report_result["anomaly"],
        "anomaly_metadata": report_result["anomaly_metadata"],
        "anomaly_facts": report_result["anomaly_facts"],
        "fact_registry": report_result["fact_registry"],
        "anomaly_narrative": report_result["anomaly_narrative"],
        "narrative": report_result["narrative"],
        "narrative_source": report_result["narrative_source"]
    }

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(
            report_data,
            file,
            indent=4,
            ensure_ascii=False,
            default=str
        )

    print("JSON report saved:", report_path)

    return report_path


# --------------------------------------------------
# 8. MAIN REPORT PIPELINE
# --------------------------------------------------

def run_report(requested_month=None):

    config = load_config()

    # Load analytics data

    monthly_kpis, monthly_category, monthly_state = (
        load_report_data()
    )

    print("Analytics data loaded successfully.")

    # Determine reporting month

    as_of_month = get_as_of_month(
        monthly_kpis,
        requested_month
    )

    as_of = as_of_month.strftime("%Y-%m")

    print("Reporting month:", as_of)

    # Build full monthly facts

    monthly_facts = build_monthly_report_facts(
        monthly_kpis,
        monthly_category,
        monthly_state,
        as_of
    )

    print("Monthly KPI facts prepared.")

    # Detect anomalies

    anomalies = detect_gmv_anomalies(
        monthly_kpis,
        window=config["anomaly"]["window"],
        threshold=config["anomaly"]["threshold"]
    )

    # Only report an anomaly belonging to the selected month.
    # Do not select an unrelated historical anomaly.

    anomaly = next(
        (
            item for item in anomalies
            if item["is_anomaly"]
            and pd.Timestamp(item["month"]).to_period("M")
            == as_of_month.to_period("M")
        ),
        None
    )

    print(
        "Anomaly detected for reporting month:",
        anomaly is not None
    )

    anomaly_facts = None
    fact_registry = []
    anomaly_narrative = None
    narrative_source = "template"

    anomaly_metadata = None

    # Generate anomaly commentary only when the selected
    # reporting month is actually flagged.

    if anomaly is not None:

        current_month = pd.Timestamp(anomaly["month"])
        previous_month = current_month - pd.DateOffset(months=1)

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

        anomaly_facts = build_gmv_anomaly_facts(
            anomaly,
            category_comparison,
            state_comparison
        )

        fact_registry = build_gmv_anomaly_fact_registry(
            anomaly,
            category_comparison,
            state_comparison
        )

        anomaly_narrative, narrative_source = generate_narrative(
            anomaly_facts,
            use_llm=config["llm"]["enabled"]
        )

        anomaly_metadata = {
            "baseline_months": anomaly["baseline_months"],
            "baseline_start": anomaly["baseline_start"],
            "baseline_end": anomaly["baseline_end"],
            "baseline_window": anomaly["baseline_window"],
            "anomaly_threshold": anomaly["anomaly_threshold"]
        }

        print(
            "Anomaly narrative generated using:",
            narrative_source
        )

    else:

        print(
            "No significant GMV anomaly for the reporting month."
        )

    # Build final report result

    report_result = {
        "as_of": as_of,

        "monthly_facts": monthly_facts,

        "anomaly": anomaly,
        "anomaly_metadata": anomaly_metadata,

        "anomaly_facts": anomaly_facts,
        "fact_registry": fact_registry,

        "anomaly_narrative": anomaly_narrative,

        "narrative": None,
        "narrative_source": narrative_source
    }

    # Build complete deterministic monthly report

    report_result["narrative"] = build_monthly_markdown(
        report_result,
        config
    )

    # Save reports

    save_markdown_report(report_result, config)
    save_json_report(report_result, config)

    print("\nMonthly report generated successfully.")

    return report_result


# --------------------------------------------------
# 9. COMMAND LINE ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":

    parser = argparse.ArgumentParser(
        description="Generate the monthly KPI report."
    )

    parser.add_argument(
        "--as-of",
        type=str,
        default=None,
        help="Reporting month in YYYY-MM format."
    )

    args = parser.parse_args()

    try:
        run_report(requested_month=args.as_of)

    except ValueError as error:
        parser.error(str(error))
