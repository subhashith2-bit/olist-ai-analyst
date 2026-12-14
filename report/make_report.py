
import argparse
import json
import pandas as pd
from report.narrative import generate_no_anomaly_narrative
from pathlib import Path

from report.config import load_config
from report.metrics import load_report_data

from report.anomalies import (
    detect_gmv_anomalies,
    compare_segment_gmv
)

from report.narrative import (
    build_gmv_anomaly_facts,
    generate_narrative
)



def get_as_of_month(monthly_kpis, requested_month=None):
    """
    Return the reporting cutoff month.

    Default: latest complete month in the dataset.
    Override: user-provided YYYY-MM.
    """

    monthly_kpis = monthly_kpis.copy()

    monthly_kpis["month"] = pd.to_datetime(
        monthly_kpis["month"]
    )

    if requested_month is None:

        complete_months = monthly_kpis[
            monthly_kpis["is_partial_month"] == False
        ]

        if complete_months.empty:
            raise ValueError(
                "No complete months found in monthly_kpis."
            )

        return complete_months["month"].max()

    # Strict YYYY-MM validation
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
            "Invalid --as-of value. "
            "Use YYYY-MM, for example 2017-11."
        )

    matching_month = monthly_kpis[
        monthly_kpis["month"] == as_of_month
    ]

    if matching_month.empty:
        raise ValueError(
            f"Month {requested_month} does not exist in the dataset."
        )

    if matching_month.iloc[0]["is_partial_month"]:
        raise ValueError(
            f"Month {requested_month} is a partial month."
        )

    return as_of_month


def save_markdown_report(report_result, config):
    """Save the generated business narrative as Markdown."""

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


def save_json_report(report_result, config):
    """Save structured business report data as JSON."""

    project_root = Path(__file__).resolve().parent.parent

    reports_dir = project_root / config["report"]["output_dir"]
    reports_dir.mkdir(parents=True, exist_ok=True)

    report_path = (
        reports_dir / config["report"]["json_filename"]
    )

    report_data = {
        "as_of": report_result["as_of"],
        "anomaly": report_result["anomaly"],
        "facts": report_result["facts"],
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


def run_report(requested_month=None):
    """
    Run the automated monthly KPI reporting pipeline.
    """

    config = load_config()

    # 1. Load analytics data
    monthly_kpis, monthly_category, monthly_state = load_report_data()

    print("Analytics data loaded successfully.")

    # 2. Determine reporting cutoff month
    as_of_month = get_as_of_month(
        monthly_kpis,
        requested_month
    )

    print(
        "Reporting cutoff month:",
        as_of_month.strftime("%Y-%m")
    )

    # 3. Detect GMV anomalies
    anomalies = detect_gmv_anomalies(
        monthly_kpis,
        window=config["anomaly"]["window"],
        threshold=config["anomaly"]["threshold"]
    )

    # Keep only anomalies up to the reporting cutoff
    detected_anomalies = [
        item for item in anomalies
        if item["is_anomaly"]
        and pd.Timestamp(item["month"]) <= as_of_month
    ]

    print("Anomalies detected:", len(detected_anomalies))

    # Handle the case where no anomalies were detected
    if not detected_anomalies:

        print("No significant GMV anomalies detected.")

        report_result = {
            "as_of": as_of_month.strftime("%Y-%m"),
            "anomaly": None,
            "facts": {},
            "narrative": generate_no_anomaly_narrative(
                as_of_month.strftime("%Y-%m")
            ),
            "narrative_source": "template",
            "category_comparison": [],
            "state_comparison": []
        }

        save_markdown_report(report_result, config)
        save_json_report(report_result, config)

        return report_result

    # 4. Select the strongest eligible anomaly
    anomaly = max(
        detected_anomalies,
        key=lambda item: abs(item["robust_zscore"])
    )

    print("Selected anomaly:", anomaly["month"])

    # 5. Identify previous and current months
    current_month = pd.Timestamp(anomaly["month"])
    previous_month = current_month - pd.DateOffset(months=1)

    # 6. Compare category-level GMV
    category_comparison = compare_segment_gmv(
        monthly_category,
        "category",
        "category_gmv",
        previous_month,
        current_month
    )

    # 7. Compare state-level GMV
    state_comparison = compare_segment_gmv(
        monthly_state,
        "state",
        "state_gmv",
        previous_month,
        current_month
    )

    print("Category comparison completed.")
    print("State comparison completed.")

    # 8. Build verified facts
    facts = build_gmv_anomaly_facts(
        anomaly,
        category_comparison,
        state_comparison
    )

    print("Verified facts prepared.")

    # 9. Generate business narrative
    narrative, narrative_source = generate_narrative(
        facts,
        use_llm=config["llm"]["enabled"]
    )

    print("Narrative generated using:", narrative_source)

    # 10. Collect report results
    report_result = {
        "as_of": as_of_month.strftime("%Y-%m"),
        "anomaly": anomaly,
        "facts": facts,
        "narrative": narrative,
        "narrative_source": narrative_source,
        "category_comparison": category_comparison,
        "state_comparison": state_comparison
    }

    # 11. Save reports
    save_markdown_report(report_result, config)
    save_json_report(report_result, config)

    return report_result



if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate the monthly KPI report."
    )

    parser.add_argument(
        "--as-of",
        type=str,
        default=None,
        help="Reporting cutoff month in YYYY-MM format."
    )

    args = parser.parse_args()

    try:
        run_report(requested_month=args.as_of)
    except ValueError as error:
        parser.error(str(error))
