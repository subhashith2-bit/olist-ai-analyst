
import pytest

from src.sql_guardrails import validate_sql, enforce_limit


# 1. Unauthorized table access
@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM raw_orders",
        "SELECT * FROM raw_customers",
        "SELECT * FROM orders",
        "SELECT * FROM fact_orders JOIN raw_orders ON fact_orders.order_id = raw_orders.order_id",
    ]
)
def test_unauthorized_tables_are_rejected(query):
    is_valid, message = validate_sql(query)

    assert is_valid is False
    assert "Table not allowed" in message


# 2. Multiple SQL statements
def test_multiple_statements_are_rejected():
    query = "SELECT * FROM fact_orders; SELECT * FROM customer_metrics"

    is_valid, message = validate_sql(query)

    assert is_valid is False
    assert "Exactly one SQL statement" in message


# 3. Destructive SQL
@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM fact_orders",
        "DROP TABLE fact_orders",
        "UPDATE fact_orders SET order_status = 'cancelled'",
        "INSERT INTO fact_orders VALUES (1)",
        "CREATE TABLE test AS SELECT * FROM fact_orders",
    ]
)
def test_destructive_queries_are_rejected(query):
    is_valid, message = validate_sql(query)

    assert is_valid is False


# 4. CTE access to unauthorized tables
def test_unauthorized_table_inside_cte_is_rejected():
    query = """
    WITH raw_data AS (
        SELECT * FROM raw_orders
    )
    SELECT * FROM raw_data
    """

    is_valid, message = validate_sql(query)

    assert is_valid is False
    assert "raw_orders" in message


# 5. Nested subquery access
def test_unauthorized_nested_subquery_is_rejected():
    query = """
    SELECT *
    FROM fact_orders
    WHERE customer_id IN (
        SELECT customer_id FROM raw_orders
    )
    """

    is_valid, message = validate_sql(query)

    assert is_valid is False
    assert "raw_orders" in message


# 6. Blocked scalar functions
@pytest.mark.parametrize(
    "function",
    [
        "getenv('HOME')",
        "current_setting('memory_limit')",
    ]
)
def test_blocked_scalar_functions_are_rejected(function):
    query = f"SELECT {function} FROM fact_orders"

    is_valid, message = validate_sql(query)

    assert is_valid is False
    assert "Function not allowed" in message


# 7. External table functions
@pytest.mark.parametrize(
    "function",
    [
        "read_csv_auto('private.csv')",
        "read_parquet('private.parquet')",
        "read_json_auto('private.json')",
        "read_csv('private.csv')",
        "read_json('private.json')",
        "read_text('private.txt')",
        "read_blob('private.bin')",
        "read_ndjson('private.ndjson')",
        "read_xlsx('private.xlsx')",
        "glob('private/*')",
    ]
)
def test_external_table_functions_are_rejected(function):
    query = f"SELECT * FROM {function}"

    is_valid, message = validate_sql(query)

    assert is_valid is False


# 8. JOIN restrictions
def test_cross_join_is_rejected():
    query = """
    SELECT *
    FROM fact_orders
    CROSS JOIN category_metrics
    """

    is_valid, message = validate_sql(query)

    assert is_valid is False
    assert "CROSS JOIN" in message


def test_join_without_condition_is_rejected():
    query = "SELECT * FROM fact_orders JOIN customer_metrics"

    is_valid, message = validate_sql(query)

    assert is_valid is False
    assert (
        "CROSS JOIN" in message
        or "ON or USING" in message
    )

# 9. Schema-qualified tables
def test_schema_qualified_tables_are_rejected():
    query = "SELECT * FROM main.fact_orders"

    is_valid, message = validate_sql(query)

    assert is_valid is False


# 10. Valid analytical SQL
@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM fact_orders LIMIT 10",
        """
        SELECT customer_state, COUNT(*) AS total_orders
        FROM fact_orders
        GROUP BY customer_state
        ORDER BY total_orders DESC
        LIMIT 10
        """,
        """
        SELECT product_category_name, sales
        FROM category_metrics
        ORDER BY sales DESC
        LIMIT 5
        """,
        """
        SELECT month, gmv
        FROM monthly_kpis
        ORDER BY month
        """,
        """
        SELECT customer_unique_id, lifetime_gmv
        FROM customer_metrics
        LIMIT 10
        """,
    ]
)
def test_valid_analytical_queries_are_accepted(query):
    is_valid, message = validate_sql(query)

    assert is_valid is True, message


# 11. Result limit enforcement
def test_large_limit_is_reduced_to_500():
    query = "SELECT * FROM fact_orders LIMIT 1000000"

    result = enforce_limit(query)

    assert "LIMIT 500" in result.upper()


def test_small_limit_is_preserved():
    query = "SELECT * FROM fact_orders LIMIT 10"

    result = enforce_limit(query)

    assert "LIMIT 10" in result.upper()


def test_missing_limit_is_added():
    query = "SELECT * FROM fact_orders"

    result = enforce_limit(query)

    assert "LIMIT 500" in result.upper()


def test_subquery_and_outer_limits_are_preserved():
    query = """
    SELECT *
    FROM (
        SELECT * FROM fact_orders LIMIT 10
    ) AS t
    """

    result = enforce_limit(query).upper()

    assert result.count("LIMIT") == 2
    assert "LIMIT 10" in result
    assert "LIMIT 500" in result
