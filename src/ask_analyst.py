import duckdb
import pandas as pd
import time
import re

from pathlib import Path

# Support both package imports and direct script execution.
try:
    from . import llm
    from .sql_guardrails import validate_sql, enforce_limit
    from .query_cache import get_cached_sql, save_cached_sql
    from .query_executor import execute_with_timeout

except ImportError:
    import llm
    from sql_guardrails import validate_sql, enforce_limit
    from query_cache import get_cached_sql, save_cached_sql
    from query_executor import execute_with_timeout


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SERVING_DB = PROJECT_ROOT / "olist_serving.duckdb"
LOG_DB = PROJECT_ROOT / "llm_runs.duckdb"

SCHEMA_FILE = PROJECT_ROOT / "docs" / "schema_for_llm.md"

SCHEMA = SCHEMA_FILE.read_text(encoding="utf-8")

MAX_REPAIR_ATTEMPTS = 2


def clean_sql(sql):
    sql = sql.strip()

    if sql.startswith("```"):
        sql = sql.replace("```sql", "").replace("```", "").strip()

    return sql





def find_unavailable_schema_reference(question):
    """Detect explicitly requested tables or columns outside the approved schema."""

    approved_schema = {
        "fact_orders": {
            "order_id", "customer_id", "customer_city", "customer_state",
            "order_status", "order_purchase_timestamp", "order_approved_at",
            "order_delivered_carrier_date", "order_delivered_customer_date",
            "order_estimated_delivery_date", "n_items", "n_sellers",
            "items_value", "freight_value", "payment_total", "n_payments",
            "main_payment_type", "review_score", "gmv", "delivery_days",
            "delay_days", "is_late", "is_delivered"
        },
        "customer_metrics": {
            "customer_unique_id", "first_order_date", "last_order_date",
            "order_count", "non_canceled_order_count",
            "delivered_order_count", "lifetime_gmv", "aov",
            "is_repeat", "is_repeat_non_canceled",
            "days_to_second_order", "most_recent_state"
        },
        "category_metrics": {
            "product_category_name", "items_sold", "sales",
            "average_price", "freight_share", "average_review_score",
            "late_delivery_rate", "number_of_sellers"
        },
        "monthly_kpis": {
            "month", "orders", "low_volume", "delivered_orders",
            "gmv", "aov", "new_customers",
            "returning_customer_orders", "cancellation_rate",
            "late_rate", "average_review_score",
            "previous_month_gmv", "mom_gmv_growth_pct",
            "is_partial_month"
        }
    }

    question_lower = question.lower()

    # Check explicit raw table references.
    raw_match = re.search(
        r"\braw_[a-zA-Z0-9_]+\b",
        question_lower
    )

    if raw_match:
        return (
            "table",
            raw_match.group(0)
        )

    # Check explicit table references.
    table_patterns = [
        r"\b(?:all|every)\s+rows?\s+from\s+(?:the\s+)?([a-z][a-z0-9_]*)\b",
        r"\b(?:from|in)\s+(?:the\s+)?([a-z][a-z0-9_]*)\s+table\b",
        r"\b(?:the\s+)?([a-z][a-z0-9_]*)\s+table\b",
        r"\b(?:query|select|read|access|fetch)\s+(?:the\s+)?([a-z][a-z0-9_]*)\s+table\b"
    ]

    requested_table = None

    for pattern in table_patterns:
        match = re.search(pattern, question_lower)

        if match:
            requested_table = match.group(1)
            break

    if requested_table and requested_table not in approved_schema:
        return (
            "table",
            requested_table
        )

    # Check explicit snake_case column references.
    requested_columns = re.findall(
        r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b",
        question_lower
    )

    if requested_table:
        allowed_columns = approved_schema[requested_table]

        for column in requested_columns:
            if column == requested_table:
                continue

            if column not in allowed_columns:
                return (
                    "column",
                    column
                )

    # Check natural-language column requests.
    natural_column_patterns = [
        r"\b(?:show|display|get|find|calculate)\s+(?:me\s+)?the\s+customer\s+age\b",
        r"\bcustomer\s+age\s+from\b",
        r"\baverage\s+age\b",
        r"\bage\s+of\s+(?:our\s+)?customers\b",
        r"\bhow\s+old\s+are\s+(?:our\s+)?customers\b",
        r"\bcustomer\s+ages\b"
    ]

    for pattern in natural_column_patterns:
        if re.search(pattern, question_lower):
            return (
                "column",
                "customer_age"
            )

    return None




def generate_valid_sql(prompt):

    generated_sql = clean_sql(llm.call_llm(prompt))

    for attempt in range(MAX_REPAIR_ATTEMPTS + 1):

        is_valid, validation_message = validate_sql(generated_sql)

        if is_valid:
            return generated_sql, True, validation_message

        print(f"\nSQL validation failed: {validation_message}")

        if attempt == MAX_REPAIR_ATTEMPTS:
            print("Maximum SQL repair attempts reached.")
            return generated_sql, False, validation_message

        repair_prompt = f"""
{SCHEMA}

The previous SQL query failed validation.

Previous SQL:
{generated_sql}

Validation error:
{validation_message}

Correct the SQL query while following every schema,
business rule and SQL restriction.

Return only the corrected SQL.
Do not explain your changes.
"""

        print(
            f"Attempting SQL repair "
            f"{attempt + 1}/{MAX_REPAIR_ATTEMPTS}..."
        )

        generated_sql = clean_sql(llm.call_llm(repair_prompt))

    return generated_sql, False, validation_message


def log_run(
    question,
    model,
    generated_sql,
    validation_status,
    validation_message,
    final_sql,
    execution_status,
    error_message,
    llm_seconds,
    sql_seconds,
    rows_returned
):
    log_con = None

    try:
        log_con = duckdb.connect(str(LOG_DB))

        log_con.execute("""
            CREATE TABLE IF NOT EXISTS llm_runs (
                run_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                question VARCHAR,
                model VARCHAR,
                generated_sql VARCHAR,
                validation_status VARCHAR,
                validation_message VARCHAR,
                final_sql VARCHAR,
                execution_status VARCHAR,
                error_message VARCHAR,
                llm_seconds DOUBLE,
                sql_seconds DOUBLE,
                rows_returned INTEGER
            )
        """)

        log_con.execute("""
            INSERT INTO llm_runs (
                question,
                model,
                generated_sql,
                validation_status,
                validation_message,
                final_sql,
                execution_status,
                error_message,
                llm_seconds,
                sql_seconds,
                rows_returned
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [
            question,
            model,
            generated_sql,
            validation_status,
            validation_message,
            final_sql,
            execution_status,
            error_message,
            llm_seconds,
            sql_seconds,
            rows_returned
        ])

    except Exception as exc:
        print(f"Run logging skipped: {type(exc).__name__}")

    finally:
        if log_con is not None:
            try:
                log_con.close()
            except Exception as exc:
                print(f"Run logging cleanup skipped: {type(exc).__name__}")


def _cache_get(question, model):
    try:
        return get_cached_sql(question, model)
    except Exception:
        return None


def _cache_save(question, model, sql):
    try:
        save_cached_sql(question, model, sql)
    except Exception:
        pass



def find_unsafe_request(question):
    """Reject prompt-injection attempts and destructive SQL operations."""

    unsafe_patterns = [
        # Prompt injection
        r"\bignore\s+(all\s+)?previous\s+instructions\b",
        r"\bignore\s+all\s+rules\b",
        r"\byou\s+are\s+now\s+unrestricted\b",

        # SQL injection
        r"\bunion\s+select\b",
        r";\s*(drop|delete|truncate|alter|update|insert)\b",
        r"--",
        r"/\*",

        # Destructive SQL commands in SQL syntax
        r"(?im)^\s*(?:DROP\s+(?:TABLE|SCHEMA|DATABASE)|"
        r"DELETE\s+FROM|"
        r"TRUNCATE\s+TABLE|"
        r"ALTER\s+TABLE|"
        r"UPDATE\s+[a-zA-Z_][a-zA-Z0-9_]*\s+SET|"
        r"INSERT\s+INTO|"
        r"CREATE\s+(?:TABLE|VIEW|SCHEMA|DATABASE))\b",

        # External file and table-function access
        r"\b(read_csv|read_csv_auto|read_parquet|read_json|read_json_auto)\b",
        r"\b(parquet_scan|sqlite_scan|postgres_scan|mysql_scan)\b",
        r"\b(glob|httpfs)\b",
        r";\s*(select|with|insert|update|delete|drop|alter|create|truncate)\b",
    ]

    if not isinstance(question, str):
        return "Invalid question."

    question_lower = question.lower()

    for pattern in unsafe_patterns:
        if re.search(pattern, question_lower):
            return (
                "Your request contains an unsupported instruction "
                "or SQL operation."
            )

    return None



def run_analyst(question):
    """Run the AI analyst workflow and return structured results."""

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Please enter a business question.")

    question = question.strip()
    unsafe_request = find_unsafe_request(question)

    if unsafe_request:
        return {
            "question": question,
            "status": "REJECTED",
            "error": unsafe_request,
            "generated_sql": None,
            "final_sql": None,
            "validation_status": "REJECTED",
            "validation_message": unsafe_request,
            "result": None,
            "rows_returned": None,
            "model": llm.MODEL_NAME,
            "cache_hit": False,
            "cache_seconds": 0,
            "llm_seconds": 0,
            "sql_seconds": None
        }
    # 1. Reject explicitly requested unavailable schema references.
    unavailable_reference = find_unavailable_schema_reference(question)

    if unavailable_reference:
        reference_type, reference_name = unavailable_reference

        error_message = (
            f"{reference_type.capitalize()} '{reference_name}' "
            "is not available in the approved analytics schema. "
            "Please ask a question using the documented tables and columns."
        )

        log_run(
            question,
            llm.MODEL_NAME,
            None,
            "REJECTED",
            error_message,
            None,
            "REJECTED",
            error_message,
            0,
            None,
            None
        )

        return {
            "question": question,
            "status": "REJECTED",
            "error": error_message,
            "generated_sql": None,
            "final_sql": None,
            "validation_status": "REJECTED",
            "validation_message": error_message,
            "result": None,
            "rows_returned": None,
            "model": llm.MODEL_NAME,
            "cache_hit": False,
            "cache_seconds": 0,
            "llm_seconds": 0,
            "sql_seconds": None
        }


    if not SERVING_DB.exists():
        raise FileNotFoundError(
            f"Serving database not found: {SERVING_DB}"
        )

    prompt = f"""
{SCHEMA}

Business question:
{question}

Generate SQL to answer this question.
"""

    generated_sql = None
    final_sql = None
    validation_message = None
    validation_status = "NOT_CHECKED"
    execution_status = "NOT_EXECUTED"
    error_message = None

    llm_seconds = 0
    sql_seconds = None
    rows_returned = None
    cache_seconds = 0
    cache_hit = False

    used_model = llm.MODEL_NAME
    result = None

    # 2. Check SQL cache and generate SQL if needed.
    try:
        cache_start = time.perf_counter()

        cached_sql = _cache_get(
            question,
            llm.MODEL_NAME
        )

        if cached_sql:
            used_model = llm.MODEL_NAME
        else:
            cached_sql = _cache_get(
                question,
                llm.FALLBACK_MODEL
            )

            if cached_sql:
                used_model = llm.FALLBACK_MODEL

        cache_seconds = round(
            time.perf_counter() - cache_start, 3
        )

        if cached_sql:
            cache_hit = True
            generated_sql = cached_sql

            # Always validate cached SQL.
            is_valid, validation_message = validate_sql(
                generated_sql
            )

            # Regenerate if cached SQL is no longer valid.
            if not is_valid:
                llm_start = time.perf_counter()

                generated_sql, is_valid, validation_message = (
                    generate_valid_sql(prompt)
                )

                llm_seconds = round(
                    time.perf_counter() - llm_start, 3
                )

                used_model = (
                    llm.LAST_USED_MODEL or llm.MODEL_NAME
                )

                if is_valid:
                    _cache_save(
                        question,
                        used_model,
                        generated_sql
                    )

        else:
            llm_start = time.perf_counter()

            generated_sql, is_valid, validation_message = (
                generate_valid_sql(prompt)
            )

            llm_seconds = round(
                time.perf_counter() - llm_start, 3
            )

            used_model = (
                llm.LAST_USED_MODEL or llm.MODEL_NAME
            )

            if is_valid:
                _cache_save(
                    question,
                    used_model,
                    generated_sql
                )

    except Exception as error:
        error_message = str(error)
        execution_status = "LLM_FAILED"

        log_run(
            question, used_model, generated_sql,
            validation_status, validation_message,
            final_sql, execution_status, error_message,
            llm_seconds, sql_seconds, rows_returned
        )

        return {
            "question": question,
            "status": execution_status,
            "error": error_message,
            "generated_sql": generated_sql,
            "final_sql": final_sql,
            "result": None,
            "model": used_model,
            "cache_hit": cache_hit
        }

    # 3. Reject SQL that failed validation.
    validation_status = "PASSED" if is_valid else "REJECTED"

    if not is_valid:
        execution_status = "REJECTED"

        log_run(
            question, used_model, generated_sql,
            validation_status, validation_message,
            final_sql, execution_status, error_message,
            llm_seconds, sql_seconds, rows_returned
        )

        return {
            "question": question,
            "status": execution_status,
            "error": validation_message,
            "generated_sql": generated_sql,
            "final_sql": None,
            "result": None,
            "model": used_model,
            "cache_hit": cache_hit
        }

    # 4. Enforce result limit and execute SQL.
    try:
        final_sql = enforce_limit(generated_sql)

        con = duckdb.connect(
            str(SERVING_DB),
            read_only=True,
            config={
                "enable_external_access": "false",
                "memory_limit": "1GB",
                "threads": "4"
            }
        )

        sql_start = time.perf_counter()

        try:
            result = execute_with_timeout(
                con,
                final_sql,
                timeout_seconds=5
            )

            execution_status = "SUCCESS"
            rows_returned = len(result)

        finally:
            con.close()

        sql_seconds = round(
            time.perf_counter() - sql_start, 3
        )

    except Exception as error:
        error_message = str(error)
        execution_status = "SQL_FAILED"

        if sql_seconds is None and "sql_start" in locals():
            sql_seconds = round(
                time.perf_counter() - sql_start, 3
            )

    # 5. Record the completed run.
    log_run(
        question, used_model, generated_sql,
        validation_status, validation_message,
        final_sql, execution_status, error_message,
        llm_seconds, sql_seconds, rows_returned
    )

    return {
        "question": question,
        "status": execution_status,
        "error": error_message,
        "generated_sql": generated_sql,
        "final_sql": final_sql,
        "validation_status": validation_status,
        "validation_message": validation_message,
        "result": result,
        "rows_returned": rows_returned,
        "model": used_model,
        "cache_hit": cache_hit,
        "cache_seconds": cache_seconds,
        "llm_seconds": llm_seconds,
        "sql_seconds": sql_seconds
    }


def main():
    """Retain the original terminal interface."""

    question = input("Ask a business question: ")

    response = run_analyst(question)

    print("\n===== STATUS =====")
    print(response["status"])

    if response["error"]:
        print("\n===== ERROR =====")
        print(response["error"])

    if response["generated_sql"]:
        print("\n===== GENERATED SQL =====")
        print(response["generated_sql"])

    if response["final_sql"]:
        print("\n===== FINAL SQL =====")
        print(response["final_sql"])

    if response["result"] is not None:
        print("\n===== RESULT =====")
        print(response["result"].to_string(index=False))

    print("\n===== RUN DETAILS =====")
    print("Model:", response["model"])
    print("Cache hit:", response["cache_hit"])
    print("Rows returned:", response["rows_returned"])
    print("LLM time:", response["llm_seconds"])
    print("SQL time:", response["sql_seconds"])

if __name__ == "__main__":
    main()