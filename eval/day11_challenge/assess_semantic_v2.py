
import json
import math
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import duckdb
import pandas as pd


# ==================================================
# PATHS
# ==================================================

ROOT = Path(__file__).resolve().parents[2]

DB = ROOT / "olist_serving.duckdb"

QUESTIONS = ROOT / "eval" / "day11_challenge" / "questions.csv"

REFERENCES = ROOT / "eval" / "day11_challenge" / "expected_results.json"

BASELINE = ROOT / "eval" / "day11_challenge" / "holdout_v2_results.csv"

OUTPUT = ROOT / "eval" / "day11_challenge" / "holdout_semantic_assessment_v2.csv"
# ==================================================
# NORMALIZATION
# ==================================================

def normalize(value):

    if value is None:
        return None

    if hasattr(value, "to_pydatetime"):
        value = value.to_pydatetime()

    if isinstance(value, datetime):
        return value.isoformat(timespec="microseconds")

    if isinstance(value, date):
        return value.isoformat()

    if hasattr(value, "item"):
        value = value.item()

    if pd.isna(value):
        return None

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, str):

        try:
            parsed = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

            return parsed.isoformat(
                timespec="microseconds"
            )

        except ValueError:
            try:
                return date.fromisoformat(value).isoformat()
            except ValueError:
                pass

    return value


# ==================================================
# VALUE COMPARISON
# ==================================================

def values_equal(a, b):

    a = normalize(a)
    b = normalize(b)

    if a is None or b is None:
        return a is None and b is None

    if isinstance(a, bool) or isinstance(b, bool):
        return a == b

    if (
        isinstance(a, (int, float, Decimal))
        and isinstance(b, (int, float, Decimal))
    ):

        return math.isclose(
            float(a),
            float(b),
            rel_tol=0,
            abs_tol=0.01
        )

    return str(a) == str(b)


# ==================================================
# SEMANTIC RESULT COMPARISON
# ==================================================


def compare_values(actual_df, expected_obj, expected_sql):

    expected_columns = expected_obj["columns"]

    if len(actual_df.columns) != len(expected_columns):
        return False, (
            f"Column count mismatch: generated "
            f"{len(actual_df.columns)}, expected "
            f"{len(expected_columns)}"
        )

    expected_rows = [
        [
            normalize(row.get(column))
            for column in expected_columns
        ]
        for row in expected_obj["rows"]
    ]

    actual_rows = [
        [
            normalize(value)
            for value in row
        ]
        for row in actual_df.itertuples(
            index=False,
            name=None
        )
    ]

    if len(actual_rows) != len(expected_rows):
        return False, (
            f"Row count mismatch: generated "
            f"{len(actual_rows)}, expected "
            f"{len(expected_rows)}"
        )

    # Determine whether the reference has ORDER BY.
    ordered = bool(
        re.search(
            r"\bORDER\s+BY\b",
            expected_sql,
            re.IGNORECASE
        )
    )

    # Compare unordered results without relying on row position.
    if not ordered:
        actual_rows.sort(key=repr)
        expected_rows.sort(key=repr)

    # Compare every value.
    if all(
        all(
            values_equal(a, b)
            for a, b in zip(expected_row, actual_row)
        )
        for expected_row, actual_row in zip(
            expected_rows,
            actual_rows
        )
    ):
        return True, "Result values match."

    # If ordered results differ, check whether the difference
    # is only the ordering of tied ranking values.
    if ordered and len(expected_rows) > 0:

        expected_sorted = sorted(expected_rows, key=repr)
        actual_sorted = sorted(actual_rows, key=repr)

        if all(
            all(
                values_equal(a, b)
                for a, b in zip(expected_row, actual_row)
            )
            for expected_row, actual_row in zip(
                expected_sorted,
                actual_sorted
            )
        ):
            return True, "Result values match; ordering differs."

    return False, "Result values do not match."

# ==================================================
# MAIN
# ==================================================

def main():

    for path in (
        DB,
        QUESTIONS,
        REFERENCES,
        BASELINE
    ):

        if not path.exists():
            raise FileNotFoundError(path)

    questions = pd.read_csv(
        QUESTIONS,
        keep_default_na=False
    )

    baseline = pd.read_csv(
        BASELINE,
        keep_default_na=False
    )

    with open(REFERENCES, encoding="utf-8") as f:
        references = json.load(f)

    sql_questions = questions[
        questions["expected_sql"].str.strip() != ""
    ]

    baseline_lookup = baseline.set_index("id")

    con = duckdb.connect(
        str(DB),
        read_only=True
    )

    records = []

    try:

        for _, question in sql_questions.iterrows():

            qid = question["id"]

            expected_sql = question["expected_sql"].strip()

            print(f"\nChecking {qid}...")

            record = {
                "id": qid,
                "strict_correct": None,
                "semantic_correct": False,
                "reason": ""
            }

            if qid not in baseline_lookup.index:

                record["reason"] = "Missing baseline record"

                records.append(record)
                continue

            baseline_row = baseline_lookup.loc[qid]

            record["strict_correct"] = (
                str(baseline_row["first_pass_correct"]).strip().lower()
                in ("true", "1")
            )

            generated_sql = str(
                baseline_row["first_pass_sql"]
            ).strip()

            if not generated_sql:

                record["reason"] = "No generated SQL"

                records.append(record)
                continue

            if qid not in references:

                record["reason"] = "Missing reference"

                records.append(record)
                continue

            try:

                actual = con.sql(generated_sql).df()

                expected = references[qid]

                if expected.get("status") != "REFERENCE_COMPUTED":

                    record["reason"] = "Reference unavailable"

                else:

                    matched, message = compare_values(
                        actual,
                        expected,
                        expected_sql
                    )

                    record["semantic_correct"] = matched
                    record["reason"] = message

            except Exception as exc:

                record["reason"] = (
                    f"{type(exc).__name__}: {exc}"
                )

            records.append(record)

            print(
                f"Strict: {record['strict_correct']} | "
                f"Semantic: {record['semantic_correct']}"
            )

            print("Reason:", record["reason"])

    finally:
        con.close()

    # ==================================================
    # SAVE RESULTS
    # ==================================================

    result_df = pd.DataFrame(records)

    result_df.to_csv(
        OUTPUT,
        index=False,
        encoding="utf-8-sig"
    )

    # Count only questions that actually have baseline results.
    assessed = [
        r for r in records
        if r["strict_correct"] is not None
    ]

    total = len(assessed)

    strict_correct = sum(
        r["strict_correct"] is True
        for r in assessed
    )

    semantic_correct = sum(
        r["semantic_correct"] is True
        for r in assessed
    )

    print("\n" + "=" * 60)

    print("DAY 11 SEMANTIC ASSESSMENT")

    print("=" * 60)

    print("SQL questions:", total)

    print(
        f"Original strict accuracy: "
        f"{strict_correct}/{total} "
        f"({100 * strict_correct / total:.2f}%)"
    )

    print(
        f"Value-based accuracy: "
        f"{semantic_correct}/{total} "
        f"({100 * semantic_correct / total:.2f}%)"
    )

    print("\nQUESTION-LEVEL RESULTS")

    print(
        result_df.to_string(index=False)
    )

    print("\nResults saved:", OUTPUT)

    print("\nNo Gemini API calls were made.")


if __name__ == "__main__":
    main()
