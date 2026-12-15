
PROVENANCE_REGISTRY = {
    "Q_MONTHLY_KPI_GMV": {
        "type": "sql",
        "source_file": "src/build_analytics.py",
        "source_table": "monthly_kpis",
        "description": (
            "Monthly delivered GMV calculated by summing "
            "fact_orders.gmv, grouped by order purchase month."
        ),
        "sql_logic": """
            SUM(f.gmv)
            FROM fact_orders f
            GROUP BY DATE_TRUNC(
                'month', f.order_purchase_timestamp
            )
        """
    },

    "Q_MONTHLY_CATEGORY_GMV": {
        "type": "sql",
        "source_file": "src/build_analytics.py",
        "source_table": "monthly_category_gmv",
        "description": (
            "Monthly delivered category GMV calculated from "
            "item price plus freight value."
        ),
        "sql_logic": """
            SUM(i.price + i.freight_value)
            FROM clean_order_items i
            INNER JOIN fact_orders f
                ON i.order_id = f.order_id
            WHERE f.order_status = 'delivered'
            GROUP BY month, category
        """
    },

    "Q_MONTHLY_STATE_GMV": {
        "type": "sql",
        "source_file": "src/build_analytics.py",
        "source_table": "monthly_state_gmv",
        "description": (
            "Monthly delivered state GMV calculated by "
            "summing fact_orders.gmv."
        ),
        "sql_logic": """
            SUM(gmv)
            FROM fact_orders
            WHERE order_status = 'delivered'
            GROUP BY month, customer_state
        """
    },

    "PY_ROBUST_ANOMALY_V1": {
        "type": "python",
        "source_file": "report/anomalies.py",
        "function": "calculate_robust_zscore",
        "description": (
            "Calculates the robust z-score using the historical "
            "median and median absolute deviation (MAD)."
        ),
        "formula": "0.6745 * (current_value - median) / MAD"
    },

    "PY_SEGMENT_GMV_COMPARISON_V1": {
        "type": "python",
        "source_file": "report/anomalies.py",
        "function": "compare_segment_gmv",
        "description": (
            "Calculates segment GMV change and its share "
            "of total segment GMV change."
        ),
        "formula": (
            "gmv_change = current_gmv - previous_gmv; "
            "contribution_pct = gmv_change / total_change * 100"
        )
    }
}
def get_provenance(source_query_id):
    """Return provenance metadata for a calculation."""

    if source_query_id not in PROVENANCE_REGISTRY:
        raise KeyError(
            f"Unknown provenance ID: {source_query_id}"
        )

    return PROVENANCE_REGISTRY[source_query_id]