
import math
import pandas as pd


def compare_results(actual, expected):
    expected_columns = list(expected.columns)
    actual_columns = list(actual.columns)

    # Match columns by name when possible.
    if all(col in actual_columns for col in expected_columns):
        actual = actual[expected_columns]

    # Otherwise allow positional comparison.
    elif len(actual_columns) != len(expected_columns):
        return False

    if len(actual) != len(expected):
        return False

    def row_matches(a, e):
        for av, ev in zip(a, e):
            if pd.isna(av) and pd.isna(ev):
                continue

            if pd.isna(av) or pd.isna(ev):
                return False

            if isinstance(av, (int, float)) and isinstance(ev, (int, float)):
                if not math.isclose(
                    float(av),
                    float(ev),
                    rel_tol=1e-5,
                    abs_tol=0.01
                ):
                    return False

            elif str(av) != str(ev):
                return False

        return True

    unmatched = list(expected.itertuples(index=False, name=None))

    for actual_row in actual.itertuples(index=False, name=None):
        match_index = next(
            (
                i for i, expected_row in enumerate(unmatched)
                if row_matches(actual_row, expected_row)
            ),
            None
        )

        if match_index is None:
            return False

        unmatched.pop(match_index)

    return len(unmatched) == 0
