
import numpy as np


def calculate_robust_zscore(current_value, historical_values):
    """
    Calculate robust z-score using historical median and MAD.
    """

    historical_values = np.asarray(historical_values, dtype=float)

    median = np.median(historical_values)
    mad = np.median(np.abs(historical_values - median))

    # Avoid division by zero when historical values are identical.
    if mad == 0:
        return None

    robust_zscore = (
        0.6745 * (current_value - median) / mad
    )

    return float(robust_zscore)

def detect_gmv_anomalies(
    monthly_kpis,
    window=6,
    threshold=3.5
):
    """
    Detect unusual monthly GMV using a trailing historical baseline.
    """

    df = monthly_kpis.sort_values("month").copy()

    results = []

    for i in range(len(df)):

        current = df.iloc[i]

        # Skip partial or low-volume target months.
        if current["low_volume"] or current["is_partial_month"]:
            continue

        # Use only months before the current month.
        history = df.iloc[:i]

        # Exclude partial and low-volume historical months.
        history = history[
            (~history["low_volume"]) &
            (~history["is_partial_month"])
        ]

        # Require a full historical window.
        if len(history) < window:
            continue

        baseline = history.tail(window)

        historical_values = baseline["gmv"].values

        baseline_months = (
            baseline["month"]
            .dt.strftime("%Y-%m")
            .tolist()
        )

        score = calculate_robust_zscore(
            current["gmv"],
            historical_values
        )

        if score is None:
            continue

        results.append({
            "month": current["month"],
            "gmv": current["gmv"],
            "historical_median": float(np.median(historical_values)),
            "robust_zscore": score,
            "is_anomaly": abs(score) >= threshold,
            "baseline_months": baseline_months,
            "baseline_start": baseline_months[0],
            "baseline_end": baseline_months[-1],
            "baseline_window": len(baseline_months),
            "anomaly_threshold": threshold
        })

    return results

def compare_segment_gmv(
    segment_data,
    segment_column,
    value_column,
    previous_month,
    current_month
):
    """
    Compare segment-level GMV between two months.
    """

    previous = segment_data[
        segment_data["month"] == previous_month
    ][[segment_column, value_column]]

    current = segment_data[
        segment_data["month"] == current_month
    ][[segment_column, value_column]]

    comparison = previous.merge(
        current,
        on=segment_column,
        how="outer",
        suffixes=("_previous", "_current")
    )

    comparison["gmv_previous"] = (
        comparison[f"{value_column}_previous"].fillna(0)
    )

    comparison["gmv_current"] = (
        comparison[f"{value_column}_current"].fillna(0)
    )

    comparison["gmv_change"] = (
        comparison["gmv_current"]
        - comparison["gmv_previous"]
    )
    total_change = comparison["gmv_change"].sum()

    if total_change != 0:
        comparison["contribution_pct"] = (
            comparison["gmv_change"] / total_change
        ) * 100
    else:
        comparison["contribution_pct"] = None

    return comparison[
        [
            segment_column,
            "gmv_previous",
            "gmv_current",
            "gmv_change",
            "contribution_pct"
        ]
    ].sort_values("gmv_change", ascending=False).reset_index(drop=True)


def select_top_contributors(comparison, top_n=5):
    """
    Select the strongest contributors in the direction
    of the overall GMV change.
    """

    if comparison.empty:
        return comparison.copy()

    total_change = comparison["gmv_change"].sum()

    if total_change > 0:
        selected = comparison.nlargest(top_n, "gmv_change")

    elif total_change < 0:
        selected = comparison.nsmallest(top_n, "gmv_change")

    else:
        selected = comparison.head(0)

    return selected.reset_index(drop=True)