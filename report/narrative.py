
def build_gmv_anomaly_facts(
    anomaly,
    category_comparison,
    state_comparison
):
    """Build verified facts for the GMV anomaly narrative."""

    top_categories = category_comparison.head(5)
    top_states = state_comparison.head(5)

    facts = {
        "anomaly_month": anomaly["month"].strftime("%Y-%m"),
        "gmv": round(float(anomaly["gmv"]), 2),
        "historical_median": round(
            float(anomaly["historical_median"]), 2
        ),
        "robust_zscore": round(
            float(anomaly["robust_zscore"]), 2
        ),
        "top_categories": [],
        "top_states": []
    }

    for _, row in top_categories.iterrows():
        facts["top_categories"].append({
            "name": row["category"],
            "gmv_change": round(float(row["gmv_change"]), 2),
            "contribution_pct": round(
                float(row["contribution_pct"]), 2
            )
        })

    for _, row in top_states.iterrows():
        facts["top_states"].append({
            "name": row["state"],
            "gmv_change": round(float(row["gmv_change"]), 2),
            "contribution_pct": round(
                float(row["contribution_pct"]), 2
            )
        })

    return facts

def generate_deterministic_narrative(facts):
    """
    Generate a business report without using an LLM.
    """

    def format_inr(value):
        return f"R${value:,.2f}"

    categories = facts["top_categories"]
    states = facts["top_states"]

    strongest_category = categories[0]
    strongest_state = states[0]

    lines = [
        "# Monthly Business Performance Report",
        "",
        "## 1. Performance Overview",
        "",
        (
            f"Delivered GMV for {facts['anomaly_month']} was "
            f"{format_inr(facts['gmv'])}."
        ),
        "",
        "## 2. Anomaly Detection",
        "",
        (
            f"The robust z-score was {facts['robust_zscore']}, "
            f"compared with a historical median of "
            f"{format_inr(facts['historical_median'])}."
        ),
        "",
        "The month was flagged as an unusual GMV observation.",
        "",
        "## 3. Category Contributions",
        "",
        (
            f"The largest category contribution was "
            f"{strongest_category['name']}, with a GMV increase "
            f"of {format_inr(strongest_category['gmv_change'])} "
            f"({strongest_category['contribution_pct']}%)."
        ),
        "",
        "Other leading category contributors:"
    ]

    for category in categories[1:]:
        lines.append(
            f"- {category['name']}: "
            f"{format_inr(category['gmv_change'])} "
            f"({category['contribution_pct']}%)."
        )

    lines.extend([
        "",
        "## 4. Geographic Contributions",
        "",
        (
            f"The largest state contribution was "
            f"{strongest_state['name']}, with a GMV increase "
            f"of {format_inr(strongest_state['gmv_change'])} "
            f"({strongest_state['contribution_pct']}%)."
        ),
        "",
        "Other leading state contributors:"
    ])

    for state in states[1:]:
        lines.append(
            f"- {state['name']}: "
            f"{format_inr(state['gmv_change'])} "
            f"({state['contribution_pct']}%)."
        )

    lines.extend([
        "",
        "## 5. Business Interpretation",
        "",
        (
            "The GMV anomaly coincided with increases across "
            "multiple product categories and geographic states."
        ),
        (
            "The available facts identify where GMV increased, "
            "but do not establish why it increased. "
            "The underlying cause is unknown."
        ),
        "",
        "*Narrative source: deterministic Python template.*"
    ])

    return "\n".join(lines)


def generate_no_anomaly_narrative(as_of_month):
    """
    Generate a deterministic report when no eligible GMV
    anomaly is detected.
    """

    return "\n".join([
        "# Monthly KPI Report",
        "",
        "## 1. Reporting Overview",
        "",
        f"Reporting cutoff: {as_of_month}.",
        "",
        "## 2. Anomaly Detection",
        "",
        "No significant GMV anomalies were detected "
        "within the available reporting period.",
        "",
        "## 3. Category Contributions",
        "",
        "No anomaly-specific category contribution analysis "
        "was generated.",
        "",
        "## 4. Geographic Contributions",
        "",
        "No anomaly-specific geographic contribution analysis "
        "was generated.",
        "",
        "## 5. Business Interpretation",
        "",
        "No significant GMV anomaly was identified using "
        "the configured detection methodology.",
        "This does not imply that overall business performance "
        "was unchanged.",
        "",
        "*Narrative source: deterministic Python template.*"
    ])



def generate_narrative(facts, use_llm=True):
    """
    Generate a report using Gemini.
    Verify its numerical claims and retry once if needed.
    Fall back to a deterministic Python template on failure.
    """

    if use_llm:
        try:
            from src.llm import call_llm
            from report.prompt import build_narrative_prompt
            from report.verify import verify_narrative_numbers

            prompt = build_narrative_prompt(facts)

            # First attempt
            response = call_llm(prompt)

            if response and response.strip():

                verification = verify_narrative_numbers(response, facts)

                if verification["passed"]:
                    return response, "gemini"

                print("First Gemini report failed verification.")
                print("Unsupported numbers:", verification["unsupported_numbers"])

                # Second attempt: ask Gemini to correct the report
                retry_prompt = f"""
Your previous report failed numerical verification.

Unsupported numbers:
{verification["unsupported_numbers"]}

Previous report:
{response}

Please rewrite the entire report using ONLY the verified facts
from the original prompt.

Do not introduce any unsupported numerical values.
Follow all the original reporting instructions.
"""

                retry_response = call_llm(prompt + "\n\n" + retry_prompt)

                if retry_response and retry_response.strip():

                    retry_verification = verify_narrative_numbers(
                        retry_response, facts
                    )

                    if retry_verification["passed"]:
                        return retry_response, "gemini_retry"

                    print("Second Gemini report also failed verification.")
                    print(
                        "Unsupported numbers:",
                        retry_verification["unsupported_numbers"]
                    )

        except Exception as error:
            print(f"Gemini reporting failed: {error}")

        print("Using deterministic fallback.")

    fallback = generate_deterministic_narrative(facts)

    return fallback, "template"
