"""Pure helpers for app/streamlit_app.py.

Nothing in this file imports Streamlit or DuckDB, so every function can be
unit-tested with plain pandas (see tests/test_ui_helpers.py).
"""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Any, Optional

import pandas as pd

# --------------------------------------------------------------------------
# Limits shared by the app and the tests. Tune these to your API quota.
# --------------------------------------------------------------------------
MAX_QUESTION_CHARS = 500
MAX_LIVE_PER_SESSION = 10
LIVE_COOLDOWN_SECONDS = 10
SQL_COOLDOWN_SECONDS = 3
GLOBAL_DAILY_LIVE_LIMIT = 100   # soft cap, resets when the app restarts
ROW_CAP = 500                   # must match enforce_limit() in sql_guardrails.py


# --------------------------------------------------------------------------
# Formatting
# --------------------------------------------------------------------------
def format_brl(value: Any) -> str:
    """Brazilian Real in Brazilian notation (R$ 1.153.364,20).

    Kept identical to the existing app and the report files so numbers match
    everywhere. See the README note about switching both to R$1,153,364.20.
    """
    if value is None or pd.isna(value):
        return "N/A"
    text = f"{float(value):,.2f}"
    text = text.replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {text}"


def format_count(value: Any) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{int(round(float(value))):,}"


def format_pct(fraction: Any, digits: int = 2) -> str:
    """Format a FRACTION (0.0619) as a percentage string (6.19%)."""
    if fraction is None or pd.isna(fraction):
        return "N/A"
    return f"{float(fraction) * 100:.{digits}f}%"


_MONEY_NAMES = {
    "gmv", "total_gmv", "delivered_gmv", "sales", "revenue", "aov",
    "average_order_value", "average_price", "price", "freight_value",
    "payment_value", "payment_total", "items_value", "total_amount",
    "order_value", "lifetime_gmv",
}
_MONEY_SUFFIXES = ("_gmv", "_revenue", "_amount", "_price", "_payment_value", "_sales")


def _norm(name: Any) -> str:
    return str(name).strip().lower().replace(" ", "_")


def is_money_column(name: Any) -> bool:
    n = _norm(name)
    return n in _MONEY_NAMES or n.endswith(_MONEY_SUFFIXES)


_ACRONYMS = {"gmv": "GMV", "aov": "AOV", "id": "ID", "sql": "SQL",
             "kpi": "KPI", "kpis": "KPIs", "pct": "%"}


def humanize(name: Any, capitalize: bool = True) -> str:
    """'delivered_gmv' -> 'Delivered GMV' (or 'delivered GMV' mid-sentence)."""
    words = str(name).strip().replace("_", " ").split()
    out = []
    for i, word in enumerate(words):
        lower = word.lower()
        if lower in _ACRONYMS:
            out.append(_ACRONYMS[lower])
        elif i == 0 and capitalize:
            out.append(word.capitalize())
        else:
            out.append(lower)
    return " ".join(out)


def format_label(value: Any) -> str:
    """Format a label cell (category, state, month) for display."""
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return "N/A"
    if isinstance(value, (pd.Timestamp, datetime)):
        if value.day == 1 and value.hour == 0 and value.minute == 0:
            return value.strftime("%b %Y")
        return value.strftime("%d %b %Y")
    if isinstance(value, date):
        return value.strftime("%d %b %Y")
    return str(value).replace("_", " ")


def format_value(column: Any, value: Any) -> str:
    if value is None or (not isinstance(value, str) and pd.isna(value)):
        return "N/A"
    if is_money_column(column):
        try:
            return format_brl(value)
        except (TypeError, ValueError):
            return str(value)
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int,)) or (hasattr(value, "dtype") and "int" in str(getattr(value, "dtype", ""))):
        return f"{int(value):,}"
    if isinstance(value, float):
        return f"{value:,.2f}"
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return format_label(value)


def month_label(value: Any) -> str:
    return pd.Timestamp(value).strftime("%B %Y")


# --------------------------------------------------------------------------
# Answer text and chart choice (everything is computed from the result table)
# --------------------------------------------------------------------------
def _numeric_columns(df: pd.DataFrame) -> list:
    return [
        c for c in df.columns
        if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
    ]


def make_headline(df: Optional[pd.DataFrame]) -> str:
    """One factual sentence built by code from the result, never by the model."""
    if df is None or df.empty:
        return "The query returned no rows."
    n_rows = len(df)
    if n_rows == 1:
        parts = [f"{humanize(c)}: {format_value(c, df.iloc[0][c])}" for c in df.columns[:4]]
        return "; ".join(parts)
    text = f"{n_rows:,} rows returned"
    numeric = _numeric_columns(df)
    labels = [c for c in df.columns if c not in numeric]
    if numeric and labels and df[numeric[0]].notna().any():
        y = numeric[0]
        idx = df[y].astype("float64").idxmax()
        text += (
            f". Largest {humanize(y, capitalize=False)}: "
            f"{format_label(df.loc[idx, labels[0]])} ({format_value(y, df.loc[idx, y])})"
        )
    return text


_TIME_NAME_HINTS = ("month", "date", "week", "day")


def _looks_like_time(series: pd.Series, name: Any) -> bool:
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if pd.api.types.is_numeric_dtype(series):
        return False
    if not any(hint in _norm(name) for hint in _TIME_NAME_HINTS):
        return False
    parsed = pd.to_datetime(series, errors="coerce")
    return bool(parsed.notna().all())


def pick_chart(df: Optional[pd.DataFrame]) -> Optional[dict]:
    """Decide whether a result deserves a chart. Returns {'kind','x','y'} or None."""
    if df is None or len(df) < 2 or df.shape[1] < 2:
        return None
    numeric = [
        c for c in _numeric_columns(df)
        if not _norm(c).endswith("_id") and "rank" not in _norm(c)
    ]
    non_numeric = [c for c in df.columns if c not in _numeric_columns(df)]

    x = non_numeric[0] if non_numeric else None
    if x is None:
        # e.g. (year, gmv): treat a year-like integer column as the label.
        year_like = [c for c in numeric if "year" in _norm(c)]
        if year_like:
            x = year_like[0]
            numeric = [c for c in numeric if c != x]
    candidates = [c for c in numeric if c != x]
    if x is None or not candidates:
        return None
    y = candidates[0]

    # Small ranked results should use bars, even when x is a date.
    if len(df) <= 10 and df[y].is_monotonic_decreasing:
        return {"kind": "bar", "x": x, "y": y}

    if _looks_like_time(df[x], x):
        return {"kind": "line", "x": x, "y": y}

    if len(df) <= 25:
        return {"kind": "bar", "x": x, "y": y}

    return None


# --------------------------------------------------------------------------
# Monthly data helpers
# --------------------------------------------------------------------------
def _flag(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series(False, index=df.index)
    return df[column].fillna(False).astype(bool)


def reportable_months(monthly: pd.DataFrame) -> pd.DataFrame:
    """Months that are neither partial nor low-volume, oldest first."""
    out = monthly.copy()
    out["month"] = pd.to_datetime(out["month"])
    keep = ~_flag(out, "is_partial_month") & ~_flag(out, "low_volume")
    return out[keep].sort_values("month").reset_index(drop=True)


def excluded_months(monthly: pd.DataFrame) -> list:
    """[(Timestamp, reason)] for months left out of trends and KPI comparisons."""
    out = monthly.copy()
    out["month"] = pd.to_datetime(out["month"])
    partial, low = _flag(out, "is_partial_month"), _flag(out, "low_volume")
    rows = []
    for i in out.sort_values("month").index:
        if partial[i]:
            rows.append((out.loc[i, "month"], "partial month"))
        elif low[i]:
            rows.append((out.loc[i, "month"], "under 100 orders"))
    return rows


# --------------------------------------------------------------------------
# Failures: turn internal statuses into plain, safe messages
# --------------------------------------------------------------------------
_SQL_START = re.compile(
    r"\s*(select\b.+?\bfrom\b|with\s+(recursive\s+)?[\w\"]+\s+as\s*\()",
    re.IGNORECASE | re.DOTALL,
)


def looks_like_sql(text: Optional[str]) -> bool:
    if not text:
        return False
    cleaned = re.sub(r"```(?:sql)?", " ", text)
    cleaned = re.sub(r"--[^\n]*\n|/\*.*?\*/", " ", cleaned, flags=re.DOTALL).strip()
    return _SQL_START.match(cleaned) is not None


def shorten_error(text: Optional[str], limit: int = 240) -> str:
    """First line only, file paths removed, length capped."""
    if not text:
        return "No further detail was returned."
    first = next((ln.strip() for ln in str(text).splitlines() if ln.strip()), "")
    first = re.sub(r"[A-Za-z]:\\[^\s'\"]+|(?:/[\w.\-]+){2,}", "<path>", first)
    first = re.sub(r"\s+", " ", first)
    return first if len(first) <= limit else first[: limit - 3] + "..."


def describe_failure(status: Optional[str], error: Optional[str],
                     generated_sql: Optional[str]) -> dict:
    """Map a run_analyst() failure to a user-facing message."""
    status = status or "UNKNOWN"
    if status == "REJECTED":
        if not looks_like_sql(generated_sql):
            text = (generated_sql or "").strip() or (error or "").strip()
            text = re.sub(r"\s+", " ", text)
            if len(text) > 1200:
                text = text[:1199] + "..."
            return {
                "kind": "clarify",
                "title": "The assistant did not write a query",
                "body": text or "It did not return a query for this question.",
                "hint": "Try naming the metric you mean, for example delivered GMV or item sales.",
                "sql": None,
            }
        return {
            "kind": "blocked",
            "title": "This query was blocked before it ran",
            "body": f"Reason: {shorten_error(error)}",
            "hint": "Only a single SELECT on the four analytics tables is allowed.",
            "sql": generated_sql,
        }
    if status == "SQL_FAILED":
        return {
            "kind": "sql_failed",
            "title": "The query passed the checks but could not run",
            "body": shorten_error(error),
            "hint": "The assistant may have used a column that does not exist. Try rephrasing.",
            "sql": generated_sql,
        }
    if status == "LLM_FAILED":
        return {
            "kind": "service",
            "title": "The AI service is not available right now",
            "body": "It may be busy or the free quota may be used up.",
            "hint": "The saved examples above still work.",
            "sql": None,
        }
    return {
        "kind": "other",
        "title": "Something went wrong",
        "body": "The question could not be answered.",
        "hint": "Try again, or use a saved example.",
        "sql": None,
    }


def check_live_allowed(
    question: str,
    *,
    now: float,
    session_count: int,
    last_ts: float,
    global_count: int,
    max_chars: int = MAX_QUESTION_CHARS,
    per_session: int = MAX_LIVE_PER_SESSION,
    cooldown: float = LIVE_COOLDOWN_SECONDS,
    global_limit: int = GLOBAL_DAILY_LIVE_LIMIT,
) -> tuple:
    """Return (allowed, message). Order matters: cheapest checks first."""
    q = (question or "").strip()
    if not q:
        return False, "Type a question first."
    if len(q) > max_chars:
        return False, f"Questions are limited to {max_chars} characters."
    if session_count >= per_session:
        return False, (f"You have used all {per_session} live questions for this session. "
                       "The saved examples still work.")
    wait = cooldown - (now - last_ts)
    if wait > 0:
        return False, f"Please wait {int(wait) + 1} more seconds before asking again."
    if global_count >= global_limit:
        return False, ("The shared live-question budget for today is used up. "
                       "The saved examples still work.")
    return True, ""


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------
def parse_report_label(stem: str) -> str:
    """'november_2017' -> 'November 2017'."""
    return stem.replace("_", " ").strip().title()


def anomaly_months_from_report(data: dict) -> list:
    anomaly = (data or {}).get("anomaly") or {}
    if anomaly.get("is_anomaly") and anomaly.get("month"):
        return [pd.Timestamp(anomaly["month"]).to_period("M").to_timestamp()]
    return []


def report_kpi_rows(snapshot: Optional[dict]) -> list:
    """Headline metrics for the Report tab, read from the report JSON."""
    if not snapshot:
        return []
    cur = snapshot.get("current") or {}
    prev = (snapshot.get("comparisons") or {}).get("previous_month") or {}

    def pct(key):
        v = (prev.get(key) or {}).get("change_pct")
        return None if v is None else f"{v:+.2f}%"

    def pp(key):
        v = (prev.get(key) or {}).get("change_percentage_points")
        return None if v is None else f"{v:+.2f} pp"

    def pts(key):
        v = (prev.get(key) or {}).get("change_points")
        return None if v is None else f"{v:+.2f} pts"

    review = cur.get("average_review_score")
    return [
        {"label": "Delivered GMV", "value": format_brl(cur.get("gmv")),
         "delta": pct("gmv"), "delta_color": "normal"},
        {"label": "Delivered orders", "value": format_count(cur.get("delivered_orders")),
         "delta": pct("delivered_orders"), "delta_color": "normal"},
        {"label": "Average order value", "value": format_brl(cur.get("aov")),
         "delta": pct("aov"), "delta_color": "normal"},
        {"label": "Late delivery rate", "value": format_pct(cur.get("late_rate")),
         "delta": pp("late_rate"), "delta_color": "inverse"},
        {"label": "Cancellation rate", "value": format_pct(cur.get("cancellation_rate")),
         "delta": pp("cancellation_rate"), "delta_color": "inverse"},
        {"label": "Average review score",
         "value": "N/A" if review is None else f"{review:.2f} / 5",
         "delta": pts("average_review_score"), "delta_color": "normal"},
    ]

_REFUSAL_LITERAL = re.compile(
    r"select\s+'((?:error|cannot|can't|unable|sorry|outside|not available)[^']*)'",
    re.IGNORECASE,
)


def refusal_message(sql, df):
    """Detect model-generated refusal SQL that appears as an empty result."""
    if not sql or df is None:
        return None

    match = _REFUSAL_LITERAL.search(sql)

    if not match:
        return None

    is_empty = len(df) == 0

    is_message_row = (
        df.shape == (1, 1)
        and any(
            word in _norm(df.columns[0])
            for word in ("error", "message")
        )
    )

    if not (is_empty or is_message_row):
        return None

    message = match.group(1).strip()

    message = re.sub(
        r"^(error|sorry)\s*:\s*",
        "",
        message,
        flags=re.IGNORECASE,
    )

    return message or None
