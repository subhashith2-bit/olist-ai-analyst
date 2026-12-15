
import re



def normalize_number(value):
    value = value.strip()

    # Remove trailing sentence punctuation.
    value = value.rstrip(".,")

    if not value:
        raise ValueError("Empty number")

    # Both separators present: the last one is the decimal separator.
    if "." in value and "," in value:
        if value.rfind(".") > value.rfind(","):
            # English: 606,341.88
            value = value.replace(",", "")
        else:
            # Brazilian: 606.341,88
            value = value.replace(".", "").replace(",", ".")

    elif "," in value:
        # Comma followed by exactly three digits = thousands separator.
        if len(value.split(",")[-1]) == 3:
            value = value.replace(",", "")
        else:
            value = value.replace(",", ".")

    return round(float(value), 2)




def verify_narrative_numbers(narrative, facts):
    """Check numerical claims and duplicate currency amounts."""

    allowed_numbers = set()

    def add_number(value):
        allowed_numbers.add(round(float(value), 2))

    add_number(facts["gmv"])
    add_number(facts["historical_median"])
    add_number(facts["robust_zscore"])

    # Allow verified anomaly metadata values in the narrative.
    anomaly_metadata = facts.get("anomaly_metadata", {})

    if anomaly_metadata:
        add_number(anomaly_metadata["baseline_window"])
        add_number(anomaly_metadata["anomaly_threshold"])

    for category in facts["top_categories"]:
        add_number(category["gmv_change"])
        add_number(category["contribution_pct"])

    for state in facts["top_states"]:
        add_number(state["gmv_change"])
        add_number(state["contribution_pct"])

    # Remove ISO dates.
    cleaned = re.sub(
        r"\b\d{4}-\d{2}(?:-\d{2})?\b",
        "",
        narrative
    )

    # Remove numbered Markdown headings and list labels.
    cleaned = re.sub(
        r"(?m)^\s*(?:#{1,6}\s*)?[*_`]*\s*\d+\.[*_`]*\s*",
        "",
        cleaned
    )

    # Match grouped numbers, decimal values and integers.
    matches = re.findall(
        r"(?<![\w])[-+]?\d[\d.,]*(?![\w])",
        cleaned
    )

    unsupported_numbers = []

    for match in matches:

        if re.fullmatch(r"\d{4}[,.]?", match):
            continue

        try:
            value = normalize_number(match)
        except ValueError:
            continue

        if value not in allowed_numbers:
            unsupported_numbers.append(match)

    # Detect repeated currency amounts.
    currency_matches = re.findall(
        r"R\$\s*([-+]?\d[\d.,]*)",
        narrative,
        flags=re.IGNORECASE
    )

    normalized_currency = []

    for match in currency_matches:
        try:
            normalized_currency.append(normalize_number(match))
        except ValueError:
            continue

    seen = set()
    duplicate_currency_values = []

    for value in normalized_currency:
        if value in seen:
            duplicate_currency_values.append(value)
        else:
            seen.add(value)

    return {
        "passed": len(unsupported_numbers) == 0,
        "unsupported_numbers": unsupported_numbers,
        "duplicate_currency_values": duplicate_currency_values
    }