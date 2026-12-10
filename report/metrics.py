
import duckdb
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVING_DB = PROJECT_ROOT / "olist_serving.duckdb"


def load_report_data():
    """Load analytics tables required for automated reporting."""

    if not SERVING_DB.exists():
        raise FileNotFoundError(
            f"Serving database not found: {SERVING_DB}"
        )

    con = duckdb.connect(str(SERVING_DB), read_only=True)

    try:
        monthly_kpis = con.sql("""
            SELECT *
            FROM monthly_kpis
            ORDER BY month
        """).df()

        monthly_category = con.sql("""
            SELECT *
            FROM monthly_category_gmv
            ORDER BY month, category_gmv DESC
        """).df()

        monthly_state = con.sql("""
            SELECT *
            FROM monthly_state_gmv
            ORDER BY month, state_gmv DESC
        """).df()

    finally:
        con.close()

    return monthly_kpis, monthly_category, monthly_state
