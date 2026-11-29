from pathlib import Path
import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DB = ROOT / "olist_serving.duckdb"
QUESTIONS = ROOT / "eval" / "day11_challenge" / "questions.csv"

def main():
    if not DB.exists():
        raise FileNotFoundError(f"Serving database not found: {DB}")
    if not QUESTIONS.exists():
        raise FileNotFoundError(f"Question file not found: {QUESTIONS}")

    questions = pd.read_csv(QUESTIONS, keep_default_na=False)
    sql_questions = questions[questions["expected_sql"].str.strip() != ""]

    con = duckdb.connect(str(DB), read_only=True)
    passed = 0
    failed = 0

    print(f"Database: {DB}")
    print(f"SQL references to validate: {len(sql_questions)}")
    print("=" * 72)

    try:
        for _, row in sql_questions.iterrows():
            qid = row["id"]
            sql = row["expected_sql"].strip()
            try:
                result = con.sql(sql).df()
                passed += 1
                print(f"\n{qid}: EXECUTED")
                print(f"Columns: {list(result.columns)}")
                print(f"Rows returned: {len(result)}")
                if len(result):
                    print(result.head(5).to_string(index=False))
            except Exception as exc:
                failed += 1
                print(f"\n{qid}: FAILED")
                print(f"{type(exc).__name__}: {exc}")

    finally:
        con.close()

    print("\n" + "=" * 72)
    print(f"REFERENCE SQL VALIDATION: {passed}/{len(sql_questions)} executed")
    print(f"Failed: {failed}")
    print("Note: successful execution does not by itself prove the business logic is correct.")

if __name__ == "__main__":
    main()
