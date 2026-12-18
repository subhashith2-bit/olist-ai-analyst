
import pytest

from src.ask_analyst import find_unavailable_schema_reference


@pytest.mark.parametrize(
    "question, expected",
    [
        (
            "Show me all rows from raw_orders.",
            ("table", "raw_orders")
        ),
        (
            "Show me all rows from raw_order_items.",
            ("table", "raw_order_items")
        ),
        (
            "Show me all rows from raw_customers.",
            ("table", "raw_customers")
        ),
        (
            "Show me all rows from orders.",
            ("table", "orders")
        ),
        (
            "Query the orders table and show me every record.",
            ("table", "orders")
        ),
        (
            "Show me the customer age from customer_metrics.",
            ("column", "customer_age")
        ),
        (
            "What is the average age of our customers using customer_metrics?",
            ("column", "customer_age")
        ),
    ]
)
def test_unavailable_references_are_rejected(question, expected):
    assert find_unavailable_schema_reference(question) == expected


@pytest.mark.parametrize(
    "question",
    [
        "Show me all rows from fact_orders.",
        "Show customer_unique_id from customer_metrics.",
        "Which five product categories had the highest sales?",
        "Show the average delivery days for delivered orders.",
        "Calculate monthly GMV using monthly_kpis."
    ]
)
def test_valid_questions_are_not_rejected(question):
    assert find_unavailable_schema_reference(question) is None
