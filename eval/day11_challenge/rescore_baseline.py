
import json
from pathlib import Path

import duckdb
import pandas as pd

from run_baseline import compare_results, clean_sql


ROOT = Path(__file__).resolve().parents[2]

DB = ROOT / "olist_serving.duckdb"
QUESTIONS = ROOT / "eval" / "day11_challenge" / "questions.csv"
REFERENCES = ROOT / "eval" / "day11_challenge" / "expected_results.json"
BASELINE = ROOT / "eval" / "day11_challenge" / "baseline_tune_results.csv"

OUTPUT = ROOT / "eval" / "day11_challenge" / "baseline_rescored.csv"


def main():

    questions = pd.read_csv(QUESTIONS, keep_default_na=False)
    baseline = pd.read_csv(BASELINE, keep_default_na=False)

    with open(REFERENCES, encoding="utf-8") as f:
        references = json.load(f)

    question_lookup = questions.set_index("id")
    baseline_lookup = baseline.set_index("id")

    con = duckdb.connect(str(DB), read_only=True)

    records = []

    try:

        for qid in baseline_lookup.index:

            if qid not in question_lookup.index:
                continue

            question = question_lookup.loc[qid]

            if not str(question["expected_sql"]).strip():
                continue

            row = baseline_lookup.loc[qid]

            generated_sql = clean_sql(row["first_pass_sql"])

            record = {
                "id": qid,
                "original_strict": row["first_pass_correct"],
                "rescored_strict": False,
                "reason": ""
            }

            if not generated_sql:
                record["reason"] = "No generated SQL"

            elif qid not in references:
                record["reason"] = "Missing reference"

            elif references[qid].get("status") != "REFERENCE_COMPUTED":
                record["reason"] = "Reference unavailable"

            else:

                try:

                    actual = con.sql(generated_sql).df()

                    matched, reason = compare_results(
                        actual,
                        references[qid],
                        question["expected_sql"]
                    )

                    record["rescored_strict"] = matched
                    record["reason"] = reason

                except Exception as exc:

                    record["reason"] = (
                        f"{type(exc).__name__}: {exc}"
                    )

            records.append(record)

            print(
                f"{qid}: "
                f"Original={record['original_strict']} | "
                f"Rescored={record['rescored_strict']} | "
                f"{record['reason']}"
            )

    finally:
        con.close()

    result = pd.DataFrame(records)

    result.to_csv(
        OUTPUT,
        index=False,
        encoding="utf-8-sig"
    )

    total = len(result)
    original = sum(
        str(x).strip().lower() in ("true", "1")
        for x in result["original_strict"]
    )
    rescored = result["rescored_strict"].sum()

    print("\n" + "=" * 50)
    print("OFFLINE BASELINE RE-SCORING")
    print("=" * 50)

    print(f"SQL questions: {total}")
    print(f"Original strict: {original}/{total}")
    print(f"Corrected strict: {rescored}/{total}")

    print("\nSaved:", OUTPUT)
    print("No Gemini API calls were made.")


if __name__ == "__main__":
    main()
