import json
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

import pandas as pd
from pathlib import Path
from datetime import datetime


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




def run_report():
    """
    Run the automated business reporting pipeline.
    """
    config = load_config()

    # 1. Load analytics data
    monthly_kpis, monthly_category, monthly_state = load_report_data()

    print("Analytics data loaded successfully.")

    # 2. Detect GMV anomalies
    anomalies = detect_gmv_anomalies(
        monthly_kpis,
        window=config["anomaly"]["window"],
        threshold=config["anomaly"]["threshold"]
    )
    # Keep only months identified as anomalies
    detected_anomalies = [
        item for item in anomalies
        if item["is_anomaly"]
    ]

    print("Anomalies detected:", len(detected_anomalies))

    # Stop if no anomalies were detected
    if not detected_anomalies:
        print("No significant GMV anomalies detected.")
        return None

    # Select the strongest anomaly
    anomaly = max(
        detected_anomalies,
        key=lambda item: abs(item["robust_zscore"])
    )

    print("Selected anomaly:", anomaly["month"])


    # 3. Identify previous and current months
    current_month = pd.Timestamp(anomaly["month"])
    previous_month = current_month - pd.DateOffset(months=1)

    # 4. Compare category-level GMV
    category_comparison = compare_segment_gmv(
        monthly_category,
        "category",
        "category_gmv",
        previous_month,
        current_month
    )

    # 5. Compare state-level GMV
    state_comparison = compare_segment_gmv(
        monthly_state,
        "state",
        "state_gmv",
        previous_month,
        current_month
    )

    print("Category comparison completed.")
    print("State comparison completed.")


    # 6. Build verified facts for the selected anomaly
    facts = build_gmv_anomaly_facts(
        anomaly,
        category_comparison,
        state_comparison
    )

    print("Verified facts prepared.")

    # 7. Generate the business narrative
    narrative, narrative_source = generate_narrative(
        facts,
        use_llm=config["llm"]["enabled"]
    )

    print("Narrative generated using:", narrative_source)

   
    # 8. Collect report results
    report_result = {
        "anomaly": anomaly,
        "facts": facts,
        "narrative": narrative,
        "narrative_source": narrative_source,
        "category_comparison": category_comparison,
        "state_comparison": state_comparison
    }

    # 9. Save Markdown report
    save_markdown_report(report_result, config)

    # 10. Save JSON report
    save_json_report(report_result, config)

    return report_result

if __name__ == "__main__":
    run_report()