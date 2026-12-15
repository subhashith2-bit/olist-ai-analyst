
from report.verify import verify_narrative_numbers


def sample_facts():
    return {
        "anomaly_month": "2017-11",
        "gmv": 1000.00,
        "historical_median": 500.00,
        "robust_zscore": 5.48,
        "top_categories": [
            {
                "category": "electronics",
                "gmv_change": 100.00,
                "contribution_pct": 10.00
            }
        ],
        "top_states": [
            {
                "state": "SP",
                "gmv_change": 200.00,
                "contribution_pct": 20.00
            }
        ]
    }


def test_correct_narrative_passes():
    facts = sample_facts()

    narrative = """
    Delivered GMV for 2017-11 was R$1,000.00.
    Historical median was R$500.00.
    Robust z-score was 5.48.
    Electronics contributed R$100.00 (10.00%).
    SP contributed R$200.00 (20.00%).
    """

    result = verify_narrative_numbers(narrative, facts)

    assert result["passed"] is True
    assert result["unsupported_numbers"] == []


def test_incorrect_narrative_fails():
    facts = sample_facts()

    narrative = """
    Delivered GMV was R$1,000.00.
    Additional revenue was R$999,999.00.
    """

    result = verify_narrative_numbers(narrative, facts)

    assert result["passed"] is False
    assert len(result["unsupported_numbers"]) > 0


def test_duplicate_currency_amount_is_allowed():
    facts = sample_facts()

    narrative = """
    Delivered GMV was R$1,000.00.
    Business interpretation: GMV remained R$1,000.00.
    """

    result = verify_narrative_numbers(narrative, facts)

    assert result["passed"] is True
    assert result["unsupported_numbers"] == []
    assert result["duplicate_currency_values"] == [1000.00]


def test_different_currency_formats_are_detected_as_duplicates():
    facts = sample_facts()

    narrative = """
    Delivered GMV was R$1,000.00.
    The same GMV was R$ 1.000,00.
    """

    result = verify_narrative_numbers(narrative, facts)

    assert result["passed"] is True
    assert result["duplicate_currency_values"] == [1000.00]
