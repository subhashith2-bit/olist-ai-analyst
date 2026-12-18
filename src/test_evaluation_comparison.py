
import duckdb
import pytest

from src.result_comparison import compare_results


@pytest.fixture(scope="module")
def connection():
    con = duckdb.connect(
        "olist_serving.duckdb",
        read_only=True
    )
    yield con
    con.close()


def test_q12_monthly_review_scores(connection):
    generated = """
        SELECT month, average_review_score
        FROM monthly_kpis
        WHERE strftime('%Y', month) = '2017'
        ORDER BY month
    """

    reference = """
        SELECT month, average_review_score
        FROM monthly_kpis
        WHERE month >= DATE '2017-01-01'
          AND month < DATE '2018-01-01'
        ORDER BY month
    """

    actual = connection.execute(generated).fetchdf()
    expected = connection.execute(reference).fetchdf()

    assert compare_results(actual, expected)


def test_q28_state_delivery_metrics(connection):
    generated = """
        SELECT
            customer_state,
            COUNT(order_id) AS delivered_order_count,
            AVG(review_score) AS average_review_score,
            ROUND(
                CAST(
                    COUNT(CASE WHEN is_late = TRUE THEN order_id END)
                    AS REAL
                ) * 100.0 /
                NULLIF(
                    COUNT(CASE WHEN is_late IS NOT NULL THEN order_id END),
                    0
                ),
                2
            ) AS late_delivery_rate_pct
        FROM fact_orders
        WHERE is_delivered = TRUE
        GROUP BY customer_state
        ORDER BY customer_state
    """

    reference = """
        SELECT
            customer_state,
            COUNT(*) FILTER (WHERE is_delivered = TRUE)
                AS delivered_order_count,
            ROUND(
                AVG(review_score) FILTER (WHERE is_delivered = TRUE),
                2
            ) AS average_review_score,
            ROUND(
                COUNT(*) FILTER (WHERE is_late = TRUE) * 100.0 /
                NULLIF(
                    COUNT(*) FILTER (WHERE is_late IS NOT NULL),
                    0
                ),
                2
            ) AS late_rate_pct
        FROM fact_orders
        GROUP BY customer_state
        ORDER BY customer_state
    """

    actual = connection.execute(generated).fetchdf()
    expected = connection.execute(reference).fetchdf()

    assert compare_results(actual, expected)
