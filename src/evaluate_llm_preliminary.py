import csv
import sys
import time
from pathlib import Path
import duckdb
import pandas as pd

from src.result_comparison import compare_results
from src.ask_analyst import SCHEMA, generate_valid_sql
from src.sql_guardrails import validate_sql, enforce_limit
from src.query_executor import execute_with_timeout

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "olist_serving.duckdb"
REPORT = ROOT / "docs" / "day10_llm_evaluation.csv"

CASES = [
    # EASY
    ("Easy", "How many orders are in the dataset?", "SELECT COUNT(*) AS total_orders FROM fact_orders"),
    ("Easy", "How many orders were delivered?", "SELECT COUNT(*) AS delivered_orders FROM fact_orders WHERE is_delivered = TRUE"),
    ("Easy", "What is the total delivered GMV in Brazilian reais?", "SELECT ROUND(SUM(gmv), 2) AS total_gmv FROM fact_orders"),
    ("Easy", "What is the average review score across orders?", "SELECT ROUND(AVG(review_score), 2) AS average_review_score FROM fact_orders"),
    ("Easy", "What percentage of customers are repeat customers?", """SELECT ROUND(COUNT(*) FILTER (WHERE is_repeat) * 100.0 / COUNT(*), 2) AS repeat_customer_rate_pct FROM customer_metrics"""),
    ("Easy", "What was the GMV in January 2018?", """SELECT ROUND(gmv, 2) AS january_gmv FROM monthly_kpis WHERE month = DATE '2018-01-01'"""),
    ("Easy", "Show the 5 categories with the highest sales.", "SELECT product_category_name, sales FROM category_metrics ORDER BY sales DESC LIMIT 5"),
    ("Easy", "Which 5 states had the most delivered orders?", """SELECT customer_state, COUNT(*) AS delivered_orders FROM fact_orders WHERE is_delivered GROUP BY customer_state ORDER BY delivered_orders DESC LIMIT 5"""),
    ("Easy", "How many orders were marked as late?", "SELECT COUNT(*) AS late_orders FROM fact_orders WHERE is_late = TRUE"),
    ("Easy", "Show the monthly GMV trend in chronological order.", "SELECT month, gmv FROM monthly_kpis ORDER BY month"),

    # MEDIUM
    ("Medium", "What is the late delivery rate by customer state, highest first?", """SELECT customer_state, ROUND(COUNT(*) FILTER (WHERE is_late = TRUE) * 100.0 / NULLIF(COUNT(*) FILTER (WHERE is_late IS NOT NULL), 0), 2) AS late_rate_pct FROM fact_orders GROUP BY customer_state ORDER BY late_rate_pct DESC"""),
    ("Medium", "What was the average review score for each month in 2017?", """SELECT month, average_review_score FROM monthly_kpis WHERE month >= DATE '2017-01-01' AND month < DATE '2018-01-01' ORDER BY month"""),
    ("Medium", "Which 10 product categories have the highest freight share?", "SELECT product_category_name, freight_share FROM category_metrics ORDER BY freight_share DESC LIMIT 10"),
    ("Medium", "Show the 10 cities with the most delivered orders.", """SELECT customer_city, COUNT(*) AS delivered_orders FROM fact_orders WHERE is_delivered GROUP BY customer_city ORDER BY delivered_orders DESC LIMIT 10"""),
    ("Medium", "How many orders used each main payment type?", "SELECT main_payment_type, COUNT(*) AS order_count FROM fact_orders GROUP BY main_payment_type ORDER BY order_count DESC"),
    ("Medium", "What is the average delivery time in days by state for delivered orders?", """SELECT customer_state, ROUND(AVG(delivery_days), 2) AS average_delivery_days FROM fact_orders WHERE is_delivered GROUP BY customer_state ORDER BY average_delivery_days DESC"""),
    ("Medium", "Show monthly returning customer order counts.", "SELECT month, returning_customer_orders FROM monthly_kpis ORDER BY month"),
    ("Medium", "Who are the 10 customers with the highest lifetime GMV?", "SELECT customer_unique_id, lifetime_gmv FROM customer_metrics ORDER BY lifetime_gmv DESC LIMIT 10"),
    ("Medium", "Compare average lifetime GMV for repeat and non-repeat customers.", """SELECT is_repeat, ROUND(AVG(lifetime_gmv), 2) AS average_lifetime_gmv FROM customer_metrics GROUP BY is_repeat ORDER BY is_repeat"""),
    ("Medium", "Show the cancellation rate for each month.", "SELECT month, cancellation_rate FROM monthly_kpis ORDER BY month"),

    # HARD
    ("Hard", "Show month-over-month GMV growth percentage for every month.", "SELECT month, mom_gmv_growth_pct FROM monthly_kpis ORDER BY month"),
    ("Hard", "For each product category, show sales and its percentage of total category sales.", """SELECT product_category_name, sales, ROUND(sales * 100.0 / NULLIF(SUM(sales) OVER (), 0), 2) AS sales_share_pct FROM category_metrics ORDER BY sales DESC"""),
    ("Hard", "What is the average time to second order, in days, among repeat customers?", """SELECT ROUND(AVG(days_to_second_order), 2) AS average_days_to_second_order FROM customer_metrics WHERE is_repeat = TRUE AND days_to_second_order IS NOT NULL"""),
    ("Hard", "What percentage of customers are repeat customers in each most recent state?", """SELECT most_recent_state, ROUND(COUNT(*) FILTER (WHERE is_repeat = TRUE) * 100.0 / NULLIF(COUNT(*), 0), 2) AS repeat_customer_rate_pct FROM customer_metrics GROUP BY most_recent_state ORDER BY repeat_customer_rate_pct DESC"""),
    ("Hard", "For each category, show its late delivery rate, highest first.", "SELECT product_category_name, late_delivery_rate FROM category_metrics ORDER BY late_delivery_rate DESC"),
    ("Hard", "Compare the average review score for late and not-late orders.", """SELECT is_late, ROUND(AVG(review_score), 2) AS average_review_score FROM fact_orders WHERE is_late IS NOT NULL GROUP BY is_late ORDER BY is_late"""),
    ("Hard", "Show the number of new customers and returning customer orders for each month.", "SELECT month, new_customers, returning_customer_orders FROM monthly_kpis ORDER BY month"),
    ("Hard", "For each state, show delivered order count, average review score, and late delivery rate.", """SELECT customer_state, COUNT(*) FILTER (WHERE is_delivered = TRUE) AS delivered_orders, ROUND(AVG(review_score) FILTER (WHERE is_delivered = TRUE), 2) AS average_review_score, ROUND(COUNT(*) FILTER (WHERE is_late = TRUE) * 100.0 / NULLIF(COUNT(*) FILTER (WHERE is_late IS NOT NULL), 0), 2) AS late_rate_pct FROM fact_orders GROUP BY customer_state ORDER BY late_rate_pct DESC"""),
    ("Hard", "Which 10 categories have the highest average review score? Show category and score.", """SELECT product_category_name, average_review_score FROM category_metrics WHERE average_review_score IS NOT NULL ORDER BY average_review_score DESC LIMIT 10"""),
    ("Hard", "For each first-order year, show customer count and repeat customer rate.", """SELECT EXTRACT(YEAR FROM first_order_date) AS first_order_year, COUNT(*) AS customer_count, ROUND(COUNT(*) FILTER (WHERE is_repeat = TRUE) * 100.0 / NULLIF(COUNT(*), 0), 2) AS repeat_customer_rate_pct FROM customer_metrics WHERE first_order_date IS NOT NULL GROUP BY 1 ORDER BY 1"""),
]

def main():
    if not DB.exists():
        print(f"Serving database not found: {DB}")
        sys.exit(1)

    REPORT.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(
        str(DB), read_only=True,
        config={"enable_external_access": "false", "memory_limit": "1GB"}
    )
    records = []
    passed = failed = 0

    print("\n===== DAY 10 TEXT-TO-SQL EVALUATION =====")
    print("30 questions | production cache bypassed\n")
    try:
        for i, (level, question, reference_sql) in enumerate(CASES, 1):
            print(f"[{i:02d}/30] {level}: {question}")
            started = time.perf_counter()
            status, reason, generated = "FAIL", "", ""
            try:
                prompt = f"{SCHEMA}\n\nBusiness question:\n{question}\n\nGenerate SQL to answer this question.\n"
                generated, valid, message = generate_valid_sql(prompt)
                if not valid:
                    raise ValueError(f"Validation rejected SQL: {message}")
                valid, message = validate_sql(generated)
                if not valid:
                    raise ValueError(f"Validation rejected SQL: {message}")

                actual = execute_with_timeout(con, enforce_limit(generated), timeout_seconds=5)
                expected = execute_with_timeout(con, enforce_limit(reference_sql), timeout_seconds=5)

                if compare_results(actual, expected):
                    status = "PASS"
                    passed += 1
                    print("    PASS")
                else:
                    failed += 1
                    reason = f"Result mismatch: generated {actual.shape}, reference {expected.shape}"
                    print("    FAIL:", reason)
            except Exception as exc:
                failed += 1
                reason = f"{type(exc).__name__}: {exc}"
                print("    FAIL:", reason)

            records.append({
                "question_id": f"Q{i:02d}", "difficulty": level,
                "question": question, "status": status,
                "seconds": round(time.perf_counter() - started, 2),
                "generated_sql": generated, "failure_reason": reason,
            })
    finally:
        con.close()

    with REPORT.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)

    print("\n===== EVALUATION SUMMARY =====")
    print(f"Total: {len(CASES)} | Passed: {passed} | Failed: {failed}")
    print(f"Overall result accuracy: {passed / len(CASES) * 100:.2f}%")
    for level in ("Easy", "Medium", "Hard"):
        group = [r for r in records if r["difficulty"] == level]
        print(f"{level}: {sum(r['status'] == 'PASS' for r in group)}/{len(group)}")
    print(f"Report saved: {REPORT}")


if __name__ == "__main__":
    main()
