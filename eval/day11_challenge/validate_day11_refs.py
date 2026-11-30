
import json
from pathlib import Path

import duckdb
import pandas as pd


ROOT = Path(__file__).resolve().parents[2]

DB = ROOT / "olist_serving.duckdb"

QUESTIONS = (
    ROOT / "eval" / "day11_challenge" / "questions.csv"
)

OUTPUT = (
    ROOT / "eval" / "day11_challenge" / "expected_results.json"
)


def main():

    if not DB.exists():
        raise FileNotFoundError(
            f"Serving database not found: {DB}"
        )

    if not QUESTIONS.exists():
        raise FileNotFoundError(
            f"Question file not found: {QUESTIONS}"
        )

    questions = pd.read_csv(
        QUESTIONS,
        keep_default_na=False
    )

    sql_questions = questions[
        questions["expected_sql"].str.strip() != ""
    ]

    # Store all expected results here.
    # Do NOT initialize this dictionary inside the loop.
    expected_results = {}

    passed = 0
    failed = 0

    con = duckdb.connect(
        str(DB),
        read_only=True
    )

    print(f"Database: {DB}")
    print(
        f"SQL references to validate: {len(sql_questions)}"
    )
    print("=" * 72)

    try:

        for _, row in sql_questions.iterrows():

            qid = row["id"]
            sql = row["expected_sql"].strip()

            try:

                result = con.sql(sql).df()

                # Save complete expected results.
                expected_results[qid] = {
                    "status": "REFERENCE_COMPUTED",
                    "columns": result.columns.tolist(),
                    "rows": json.loads(
                        result.to_json(
                            orient="records",
                            date_format="iso",
                            double_precision=15
                        )
                    )
                }

                passed += 1

                print(f"\n{qid}: EXECUTED")
                print(f"Columns: {list(result.columns)}")
                print(f"Rows returned: {len(result)}")

                if len(result):
                    print(
                        result.head(5).to_string(
                            index=False
                        )
                    )

            except Exception as exc:

                failed += 1

                expected_results[qid] = {
                    "status": "REFERENCE_FAILED",
                    "error": f"{type(exc).__name__}: {exc}"
                }

                print(f"\n{qid}: FAILED")
                print(
                    f"{type(exc).__name__}: {exc}"
                )

    finally:
        con.close()

    # Save all reference results AFTER processing all questions.
    OUTPUT.write_text(
        json.dumps(
            expected_results,
            indent=2,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print("\n" + "=" * 72)

    print(
        f"REFERENCE SQL VALIDATION: "
        f"{passed}/{len(sql_questions)} executed"
    )

    print(f"Failed: {failed}")

    print(
        f"Expected results saved: {OUTPUT}"
    )

    print(
        "Note: successful execution does not by itself "
        "prove the business logic is correct."
    )


if __name__ == "__main__":
    main()
