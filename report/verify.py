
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
    """Check numerical claims against verified facts."""

    allowed_numbers = set()

    def add_number(value):
        allowed_numbers.add(round(float(value), 2))

    add_number(facts["gmv"])
    add_number(facts["historical_median"])
    add_number(facts["robust_zscore"])

    for category in facts["top_categories"]:
        add_number(category["gmv_change"])
        add_number(category["contribution_pct"])

    for state in facts["top_states"]:
        add_number(state["gmv_change"])
        add_number(state["contribution_pct"])

    # Remove numbered list prefixes before extracting values.
    # Remove dates such as 2017-11 or 2017-11-25
    cleaned = re.sub(r"\b\d{4}-\d{2}(?:-\d{2})?\b", "", narrative)

    # Remove numbered Markdown headings such as ## 1. Performance Overview
    cleaned = re.sub(r"(?m)^\s*#{1,6}\s*\d+\.\s*", "", cleaned)

    # Remove numbered list labels such as 1. Category name
    cleaned = re.sub(r"(?m)^\s*\d+\.\s*", "", cleaned)


    # Match grouped numbers, decimal values and integers.
    matches = re.findall(
        r"(?<![\w])[-+]?\d[\d.,]*(?![\w])",
        cleaned
    )

    unsupported_numbers = []

    for match in matches:

        # Ignore standalone four-digit years.
        if match.isdigit() and len(match) == 4:
            continue

        try:
            value = normalize_number(match)
        except ValueError:
            continue

        if value not in allowed_numbers:
            unsupported_numbers.append(match)

    return {
        "passed": len(unsupported_numbers) == 0,
        "unsupported_numbers": unsupported_numbers
    }
