"""Olist AI Analyst Copilot: Streamlit front end.

Tabs: Ask (AI + saved examples), Overview, Report, SQL, About.
All formatting, limits and failure messages live in ui_helpers.py (unit-tested).
This file only wires the existing backend (src/) to the screen.
"""

import json
import os
import sys
import threading
import time
from datetime import date
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = APP_DIR.parent
for _path in (PROJECT_ROOT, APP_DIR):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import ui_helpers as h  # noqa: E402

# st.set_page_config must be the first Streamlit call.
st.set_page_config(page_title="Olist AI Analyst Copilot", layout="wide")

# Theme preference is session-local and can be switched at any time.
st.session_state.setdefault("ui_light_mode", False)
IS_LIGHT = bool(st.session_state["ui_light_mode"])

# --------------------------------------------------------------------------
# Secrets: Streamlit Cloud keeps them in st.secrets; locally .env is used.
# --------------------------------------------------------------------------
def _bootstrap_secrets():
    try:
        if not os.environ.get("GEMINI_API_KEY") and "GEMINI_API_KEY" in st.secrets:
            os.environ["GEMINI_API_KEY"] = str(st.secrets["GEMINI_API_KEY"])
    except Exception:
        pass  # no secrets file locally; src/llm.py loads .env instead


_bootstrap_secrets()

# --------------------------------------------------------------------------
# Backend (your existing code). Import errors are shown, not hidden.
# --------------------------------------------------------------------------
try:
    from src.ask_analyst import run_analyst
    st.sidebar.write("Backend module:", run_analyst.__module__)
    st.sidebar.write("Backend file:", run_analyst.__code__.co_filename)
    from src.query_executor import execute_with_timeout
    from src.sql_guardrails import enforce_limit, validate_sql
    BACKEND_ERROR = None
except Exception as exc:  # noqa: BLE001
    BACKEND_ERROR = exc

if BACKEND_ERROR is not None:
    st.error("The analysis backend could not be loaded.")
    st.code(h.shorten_error(str(BACKEND_ERROR)))
    st.stop()

LIVE_ENABLED = bool(os.environ.get("GEMINI_API_KEY"))

# --------------------------------------------------------------------------
# Paths and constants
# --------------------------------------------------------------------------
SERVING_DB = PROJECT_ROOT / "olist_serving.duckdb"
REPORTS_DIR = PROJECT_ROOT / "reports"
SAMPLES_DIR = REPORTS_DIR / "samples"
DOCS_DIR = PROJECT_ROOT / "docs"
GITHUB = "https://github.com/subhashith2-bit/olist-ai-analyst"

# Must match the config used in src/ask_analyst.py exactly: DuckDB refuses two
# connections to the same file with different settings inside one process.
# For the cloud, change "1GB" to "1GB" in BOTH files together.
DB_CONFIG = {"enable_external_access": "false", "memory_limit": "1GB"}
APPROVED_TABLES = ["monthly_kpis", "category_metrics", "customer_metrics", "fact_orders"]

MARINE, AMBER, INK = "#0F5C8C", "#D98E04", "#16212C"

CHECKS_BEFORE = ("Checked before running: one SELECT statement, approved tables only, "
                 "no joins without conditions, no table functions.")
LIMITS_WHILE = "Run with: read-only database, external file access off, 500-row cap, 5-second limit."

# Saved examples run fixed SQL and never call the AI. They use only columns the
# app already relies on. Add more after checking each result by hand.
DEMO_EXAMPLES = [
    {
        "label": "Delivered GMV by month",
        "question": "How did delivered GMV change month by month?",
        "sql": ("SELECT month, gmv AS delivered_gmv FROM monthly_kpis "
                "WHERE NOT is_partial_month AND NOT low_volume ORDER BY month"),
    },
    {
        "label": "Top 10 categories by sales",
        "question": "Which 10 product categories have the highest sales?",
        "sql": ("SELECT product_category_name, sales FROM category_metrics "
                "ORDER BY sales DESC LIMIT 10"),
    },
    {
        "label": "Delivered orders by month",
        "question": "How many orders were delivered each month?",
        "sql": ("SELECT month, delivered_orders FROM monthly_kpis "
                "WHERE NOT is_partial_month AND NOT low_volume ORDER BY month"),
    },
    {
        "label": "Average order value by month",
        "question": "What was the average order value each month?",
        "sql": ("SELECT month, aov FROM monthly_kpis "
                "WHERE NOT is_partial_month AND NOT low_volume AND delivered_orders > 0 "
                "ORDER BY month"),
    },
]

# --------------------------------------------------------------------------
# Visual system: navy/emerald dark theme + clean light theme.
# The theme switch changes CSS only; analytics and backend behaviour are untouched.
# --------------------------------------------------------------------------
THEME = {
    "bg": "#F5F8FC" if IS_LIGHT else "#0B1220",
    "surface": "#FFFFFF" if IS_LIGHT else "#111C2D",
    "surface_alt": "#F0F4F9" if IS_LIGHT else "#172438",
    "sidebar": "#FFFFFF" if IS_LIGHT else "#0A1422",
    "text": "#152238" if IS_LIGHT else "#E8EEF7",
    "muted": "#63738A" if IS_LIGHT else "#9AAAC0",
    "border": "#DCE4EE" if IS_LIGHT else "#26364B",
    "accent": "#059669" if IS_LIGHT else "#10B981",
    "accent_hover": "#047857" if IS_LIGHT else "#34D399",
    "accent_soft": "#DDF7EE" if IS_LIGHT else "#123C36",
    "shadow": "0 12px 32px rgba(15, 23, 42, .07)" if IS_LIGHT else "0 12px 32px rgba(0, 0, 0, .20)",
}
MARINE, AMBER, INK = THEME["accent"], "#D99A36", THEME["muted"]

st.markdown(
    f"""
    <style>
    :root {{ color-scheme: {'light' if IS_LIGHT else 'dark'}; }}
    html, body, [data-testid="stAppViewContainer"], .stApp {{
        background: {THEME['bg']} !important;
        color: {THEME['text']} !important;
    }}
    [data-testid="stHeader"] {{ background: transparent !important; }}
    [data-testid="stMainBlockContainer"], .block-container {{
        max-width: 1320px; padding-top: 2.1rem; padding-bottom: 4rem;
    }}
    [data-testid="stSidebar"] {{
        background: {THEME['sidebar']} !important;
        border-right: 1px solid {THEME['border']};
    }}
    [data-testid="stSidebar"] > div:first-child {{ padding: 1.3rem 1rem 1.5rem; }}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{
        color: {THEME['muted']}; line-height: 1.55;
    }}
    h1, h2, h3, h4 {{ color: {THEME['text']} !important; letter-spacing: -.025em; }}
    h1 {{ font-weight: 750 !important; }}
    h2, h3 {{ font-weight: 680 !important; }}
    p, label, li, [data-testid="stCaptionContainer"] {{ color: {THEME['text']}; }}
    [data-testid="stCaptionContainer"] {{ color: {THEME['muted']} !important; }}

    /* Top navigation */
    [data-testid="stTabs"] {{ margin-top: .25rem; }}
    [data-testid="stTabs"] [data-baseweb="tab-list"] {{
        gap: .45rem; border-bottom: 1px solid {THEME['border']};
    }}
    [data-testid="stTabs"] button[data-baseweb="tab"] {{
        color: {THEME['muted']} !important; font-weight: 620;
        padding: .85rem 1.05rem; border-radius: 10px 10px 0 0;
    }}
    [data-testid="stTabs"] button[data-baseweb="tab"]:hover {{
        color: {THEME['accent']} !important; background: {THEME['accent_soft']};
    }}
    [data-testid="stTabs"] button[aria-selected="true"] {{
        color: {THEME['accent']} !important;
    }}
    [data-testid="stTabs"] [data-baseweb="tab-highlight"] {{ background: {THEME['accent']} !important; }}

    /* Inputs and forms */
    [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
    [data-testid="stSelectbox"] [data-baseweb="select"],
    [data-testid="stNumberInput"] input {{
        background: {THEME['surface']} !important; color: {THEME['text']} !important;
        border: 1px solid {THEME['border']} !important; border-radius: 11px !important;
    }}
    [data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus {{
        border-color: {THEME['accent']} !important;
        box-shadow: 0 0 0 3px {THEME['accent_soft']} !important;
    }}
    /* Placeholder contrast: readable in both theme modes. */
    input::placeholder, textarea::placeholder {{
        color: {'#66758A' if IS_LIGHT else '#AAB8CA'} !important;
        opacity: 1 !important;
    }}
    [data-testid="stForm"] {{
        background: {THEME['surface']}; border: 1px solid {THEME['border']};
        border-radius: 18px; padding: 1.1rem 1.2rem;
        box-shadow: {THEME['shadow']};
    }}

    /* Buttons */
    .stButton > button, [data-testid="stFormSubmitButton"] button {{
        border: 1px solid {THEME['border']} !important;
        border-radius: 11px !important; min-height: 2.65rem;
        padding: .55rem 1rem; font-weight: 650 !important;
        color: {THEME['text']} !important; background: {THEME['surface']} !important;
        transition: all .16s ease-in-out;
    }}
    .stButton > button:hover {{
        border-color: {THEME['accent']} !important; color: {THEME['accent']} !important;
        transform: translateY(-1px); box-shadow: {THEME['shadow']};
    }}
    [data-testid="stFormSubmitButton"] button,
    .stButton > button[kind="primary"] {{
        background: linear-gradient(135deg, {THEME['accent']}, {THEME['accent_hover']}) !important;
        border-color: {THEME['accent']} !important; color: #FFFFFF !important;
    }}
    [data-testid="stFormSubmitButton"] button:hover,
    .stButton > button[kind="primary"]:hover {{
        filter: brightness(1.06); color: #FFFFFF !important;
    }}

    /* Containers, metrics, expanders and data */
    [data-testid="stMetric"] {{
        background: {THEME['surface']}; border: 1px solid {THEME['border']};
        border-radius: 16px; padding: 1rem 1.1rem; box-shadow: {THEME['shadow']};
    }}
    [data-testid="stMetricLabel"] {{
        color: {THEME['muted']} !important; font-size: .88rem !important;
        line-height: 1.25 !important; overflow-wrap: anywhere !important;
    }}
    [data-testid="stMetricValue"] {{
        color: {THEME['text']} !important; font-size: clamp(1.15rem, 2vw, 1.85rem) !important;
        line-height: 1.2 !important; overflow-wrap: anywhere !important;
        word-break: break-word !important; white-space: normal !important;
        overflow: visible !important; text-overflow: clip !important;
    }}
    [data-testid="stMetricValue"] > div {{
        white-space: normal !important; overflow-wrap: anywhere !important;
        word-break: break-word !important; text-overflow: clip !important;
    }}
    [data-testid="stMetricDelta"] {{ font-size: .82rem !important; }}
    [data-testid="stMetric"] {{ min-width: 0; overflow: hidden; }}
    [data-testid="stExpander"] {{
        background: {THEME['surface']}; border: 1px solid {THEME['border']};
        border-radius: 13px;
    }}
    [data-testid="stDataFrame"], [data-testid="stTable"] {{
        border: 1px solid {THEME['border']}; border-radius: 12px; overflow: hidden;
        background: {THEME['surface']} !important;
    }}
    [data-testid="stMarkdownContainer"] table {{
        width: 100%; border-collapse: collapse; background: {THEME['surface']} !important;
    }}
    [data-testid="stMarkdownContainer"] table th {{
        background: {THEME['surface_alt']} !important; color: {THEME['text']} !important;
        border-color: {THEME['border']} !important;
    }}
    [data-testid="stMarkdownContainer"] table td {{
        background: {THEME['surface']} !important; color: {THEME['text']} !important;
        border-color: {THEME['border']} !important;
    }}
    hr {{ border-color: {THEME['border']} !important; }}
    [data-testid="stAlert"] {{ border-radius: 12px; }}

    /* Sidebar identity and resource links */
    .brand-lockup {{ display:flex; align-items:center; gap:.75rem; margin:.25rem 0 1rem; }}
    .brand-mark {{
        width:42px; height:42px; border-radius:13px; display:flex; align-items:center;
        justify-content:center; color:white; font-weight:850; font-size:1.15rem;
        background:linear-gradient(145deg, {THEME['accent']}, #0F766E);
        box-shadow:0 8px 20px {THEME['accent']}33;
    }}
    .brand-title {{ color:{THEME['text']}; font-size:1.04rem; font-weight:760; line-height:1.2; }}
    .brand-subtitle {{ color:{THEME['muted']}; font-size:.76rem; margin-top:.18rem; }}
    .side-section-label {{
        color:{THEME['muted']}; font-size:.70rem; font-weight:750;
        letter-spacing:.12em; text-transform:uppercase; margin:1.2rem 0 .55rem;
    }}
    a.resource-link {{
        display:flex; align-items:center; gap:.7rem; width:100%; box-sizing:border-box;
        margin:.42rem 0; padding:.72rem .8rem; border:1px solid {THEME['border']};
        border-radius:11px; background:{THEME['surface']}; color:{THEME['text']} !important;
        text-decoration:none !important; font-size:.88rem; font-weight:620;
        transition:all .15s ease;
    }}
    a.resource-link:hover {{
        border-color:{THEME['accent']}; background:{THEME['accent_soft']};
        color:{THEME['accent']} !important; transform:translateX(2px);
    }}
    .side-status {{
        margin-top:1.2rem; padding:.8rem .85rem; border:1px solid {THEME['border']};
        border-radius:13px; background:{THEME['surface_alt']}; color:{THEME['muted']};
        font-size:.78rem; line-height:1.45;
    }}
    .side-status strong {{ color:{THEME['text']}; }}
    .page-kicker {{ color:{THEME['accent']}; text-transform:uppercase; letter-spacing:.13em;
        font-size:.72rem; font-weight:800; margin-bottom:.4rem; }}
    @media (max-width: 800px) {{
        [data-testid="stMainBlockContainer"], .block-container {{ padding:1.2rem 1rem 3rem; }}
        [data-testid="stTabs"] [data-baseweb="tab-list"] {{ gap:0; }}
        [data-testid="stTabs"] button[data-baseweb="tab"] {{ padding:.65rem .55rem; font-size:.85rem; }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------
# Small wrappers so the app works across Streamlit versions
# --------------------------------------------------------------------------
def themed_chart(chart):
    """Apply the active UI palette to Altair charts."""
    return chart.configure(
        background=THEME["surface"],
        view=alt.ViewConfig(stroke=THEME["border"]),
        axis=alt.AxisConfig(
            labelColor=THEME["muted"], titleColor=THEME["text"],
            domainColor=THEME["border"], tickColor=THEME["border"],
            gridColor=THEME["border"], gridOpacity=0.65,
        ),
        legend=alt.LegendConfig(labelColor=THEME["text"], titleColor=THEME["text"]),
        title=alt.TitleConfig(color=THEME["text"]),
    )


def show_chart(chart):
    chart = themed_chart(chart)
    try:
        st.altair_chart(chart, width="stretch")
    except TypeError:
        st.altair_chart(chart, use_container_width=True)


def show_df(df):
    # Styler keeps dataframe cells aligned with the active app theme.
    styled = (df.style
              .set_properties(**{"background-color": THEME["surface"],
                                 "color": THEME["text"],
                                 "border-color": THEME["border"]})
              .set_table_styles([
                  {"selector": "th", "props": [("background-color", THEME["surface_alt"]),
                                                    ("color", THEME["text"]),
                                                    ("border-color", THEME["border"])]},
                  {"selector": "td", "props": [("border-color", THEME["border"])]},
              ]))
    try:
        st.dataframe(styled, width="stretch", hide_index=True)
    except TypeError:
        st.dataframe(styled, use_container_width=True, hide_index=True)


def wide_button(label, key):
    try:
        return st.button(label, key=key, width="stretch")
    except TypeError:
        return st.button(label, key=key, use_container_width=True)


# --------------------------------------------------------------------------
# Database access (one short-lived connection per query, as in ask_analyst.py)
# --------------------------------------------------------------------------
def get_connection():
    if not SERVING_DB.exists():
        raise FileNotFoundError(f"Serving database not found: {SERVING_DB.name}")
    return duckdb.connect(str(SERVING_DB), read_only=True, config=DB_CONFIG)


def execute_sql(final_sql):
    con = get_connection()
    started = time.perf_counter()
    try:
        df = execute_with_timeout(con, final_sql, timeout_seconds=5)
    finally:
        con.close()
    return df, round(time.perf_counter() - started, 3)


@st.cache_data(ttl=3600, show_spinner=False)
def load_overview_data():
    con = get_connection()
    try:
        monthly = con.sql("SELECT * FROM monthly_kpis ORDER BY month").df()
        categories = con.sql(
            "SELECT * FROM category_metrics ORDER BY sales DESC LIMIT 10").df()
    finally:
        con.close()
    return monthly, categories


@st.cache_data(ttl=3600, show_spinner=False)
def load_table_columns():
    con = get_connection()
    try:
        return {t: con.sql(f"DESCRIBE {t}").df()[["column_name", "column_type"]]
                for t in APPROVED_TABLES}
    finally:
        con.close()


# --------------------------------------------------------------------------
# Shared usage counter: one soft cap across all visitors (resets on restart)
# --------------------------------------------------------------------------
@st.cache_resource
def _usage():
    return {"day": date.today().isoformat(), "count": 0, "lock": threading.Lock()}


def global_live_count():
    usage = _usage()
    with usage["lock"]:
        today = date.today().isoformat()
        if usage["day"] != today:
            usage["day"], usage["count"] = today, 0
        return usage["count"]


def bump_global_live_count():
    usage = _usage()
    with usage["lock"]:
        usage["count"] += 1


for _key, _default in {"answer": None, "live_count": 0,
                       "last_live_ts": 0.0, "last_sql_ts": 0.0}.items():
    st.session_state.setdefault(_key, _default)


# --------------------------------------------------------------------------
# Building answers
# --------------------------------------------------------------------------
def failure_answer(kind, question, failure):
    return {"kind": kind, "question": question, "ok": False, "failure": failure}


def run_saved_example(example):
    question, sql = example["question"], example["sql"]
    ok, message = validate_sql(sql)
    if not ok:
        return failure_answer("saved", question,
                              h.describe_failure("REJECTED", message, sql))
    final_sql = enforce_limit(sql)
    try:
        df, seconds = execute_sql(final_sql)
    except Exception as exc:  # noqa: BLE001
        return failure_answer("saved", question,
                              h.describe_failure("SQL_FAILED", str(exc), final_sql))
    return {"kind": "saved", "question": question, "ok": True, "df": df,
            "sql": final_sql, "rows": len(df), "seconds": seconds}


def ask_live(question):
    ok, message = h.check_live_allowed(
        question,
        now=time.time(),
        session_count=st.session_state["live_count"],
        last_ts=st.session_state["last_live_ts"],
        global_count=global_live_count(),
    )
    if not ok:
        return failure_answer("live", question, {
            "kind": "limit", "title": "Not run", "body": message,
            "hint": "", "sql": None})

    st.session_state["live_count"] += 1
    st.session_state["last_live_ts"] = time.time()
    try:
        with st.spinner("Writing the SQL, checking it, then running it..."):
            response = run_analyst(question.strip())
    except Exception:  # noqa: BLE001 - never show raw exceptions to visitors
        return failure_answer("live", question,
                              h.describe_failure("LLM_FAILED", None, None))

    if not response.get("cache_hit"):
        bump_global_live_count()

    if response.get("status") == "SUCCESS":
        df = response.get("result")
        if not isinstance(df, pd.DataFrame):
            df = pd.DataFrame(df)
        return {
            "kind": "live", "question": question, "ok": True, "df": df,
            "sql": response.get("final_sql") or response.get("generated_sql"),
            "rows": response.get("rows_returned") or len(df),
            "model": response.get("model"),
            "cache_hit": bool(response.get("cache_hit")),
            "llm_seconds": response.get("llm_seconds"),
            "seconds": response.get("sql_seconds"),
        }
    return failure_answer("live", question, h.describe_failure(
        response.get("status"), response.get("error"), response.get("generated_sql")))


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------
def display_frame(df):
    out = df.copy()
    for column in out.columns:
        if h.is_money_column(column):
            out[column] = [h.format_brl(v) for v in pd.to_numeric(out[column], errors="coerce")]
        elif pd.api.types.is_datetime64_any_dtype(out[column]):
            out[column] = out[column].dt.strftime("%Y-%m-%d")
    return out


def build_chart(df, spec):
    data = pd.DataFrame({
        "label": df[spec["x"]],
        "value": pd.to_numeric(df[spec["y"]], errors="coerce"),
    }).dropna(subset=["value"])
    y_title = h.humanize(spec["y"])
    if spec["kind"] == "line":
        data["label"] = pd.to_datetime(data["label"])
        return (alt.Chart(data)
                .mark_line(point=True, color=MARINE)
                .encode(x=alt.X("label:T", title=None),
                        y=alt.Y("value:Q", title=y_title),
                        tooltip=[alt.Tooltip("label:T", title="Date"),
                                 alt.Tooltip("value:Q", title=y_title, format=",.2f")])
                .properties(height=300))
    data["label"] = data["label"].map(h.format_label)
    return (alt.Chart(data)
            .mark_bar(color=MARINE)
            .encode(y=alt.Y("label:N", sort="-x", title=None),
                    x=alt.X("value:Q", title=y_title),
                    tooltip=[alt.Tooltip("label:N", title="Item"),
                             alt.Tooltip("value:Q", title=y_title, format=",.2f")])
            .properties(height=max(120, 28 * len(data))))


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8")
    except OSError:
        return None


def render_failure(answer):
    failure = answer["failure"]
    box = st.info if failure["kind"] == "clarify" else st.warning
    box(f"**{failure['title']}**\n\n{failure['body']}"
        + (f"\n\n{failure['hint']}" if failure.get("hint") else ""))
    if failure.get("sql"):
        with st.expander("SQL that was not run"):
            st.code(failure["sql"], language="sql")


def render_answer(answer):
    if answer is None:
        return
    st.divider()
    st.caption(f"Question: {answer['question']}")
    if not answer["ok"]:
        render_failure(answer)
        return

    df = answer["df"]

    refusal = h.refusal_message(answer.get("sql", ""), df)

    if refusal:
        st.info(
            "**The assistant could not answer this from the approved data**\n\n"
            f"{refusal}\n\n"
            "Try asking about orders, delivered GMV, categories, "
            "customers or delivery performance."
        )

        with st.expander("SQL the assistant wrote"):
            st.code(answer.get("sql", ""), language="sql")

        return

    st.markdown(f"### {h.make_headline(df)}")
    if answer["rows"] >= h.ROW_CAP:
        st.caption(f"Showing the first {h.ROW_CAP} rows. Ask a narrower question to see the rest.")

    
    spec = h.pick_chart(df)

    if spec:
        view = st.radio(
            "Result view",
            ["Chart", "Data"],
            horizontal=True,
            key="answer_result_view",
            label_visibility="collapsed"
        )

        if view == "Chart":
            show_chart(build_chart(df, spec))

            if spec["kind"] == "bar":
                st.caption(
                    "Bars are sorted by value for readability. "
                    "The table keeps the query's order."
                )

        else:
            show_df(display_frame(df))

    else:
        show_df(display_frame(df))


    with st.expander("SQL behind this answer", expanded=True):
        st.code(answer["sql"], language="sql")

    st.caption(CHECKS_BEFORE)
    st.caption(LIMITS_WHILE)
    if answer["kind"] == "saved":
        st.caption(f"Source: saved example, no AI call. {answer['rows']:,} rows in "
                   f"{answer['seconds']:.2f}s.")
    else:
        cache = ", reused from cache" if answer.get("cache_hit") else ""
        st.caption(f"Source: AI answer from {answer.get('model') or 'the model'}{cache}. "
                   f"{answer['rows']:,} rows. The headline above is computed from the result "
                   "table, not written by the model.")

    metrics_text = read_text(DOCS_DIR / "METRICS.md")
    if metrics_text:
        with st.expander("Metric definitions used by the analyst"):
            st.markdown(metrics_text)


# --------------------------------------------------------------------------
# Header and sidebar
# --------------------------------------------------------------------------
try:
    _monthly, _categories = load_overview_data()
    _monthly["month"] = pd.to_datetime(_monthly["month"])
    SCOPE = (f"{int(_monthly['orders'].sum()):,} orders from "
             f"{_monthly['month'].min():%B %Y} to {_monthly['month'].max():%B %Y}. "
             "Amounts are in Brazilian reais (R$).")
    DATA_ERROR = None
except Exception as exc:  # noqa: BLE001
    _monthly = _categories = None
    SCOPE = "Brazilian e-commerce orders, 2016 to 2018. Amounts are in Brazilian reais (R$)."
    DATA_ERROR = exc

with st.sidebar:
    st.markdown(
        "<div class='brand-lockup'><div class='brand-mark'>O</div>"
        "<div><div class='brand-title'>Olist AI Analyst</div>"
        "<div class='brand-subtitle'>Business intelligence workspace</div></div></div>",
        unsafe_allow_html=True,
    )
    st.toggle("Light theme", key="ui_light_mode", help="Switch between dark and light appearance.")
    st.markdown("<div class='side-section-label'>Workspace</div>", unsafe_allow_html=True)
    st.caption("Ask questions about Brazilian e-commerce orders. Every query is checked before it runs, and every answer shows its SQL.")
    st.markdown("<div class='side-section-label'>Project resources</div>", unsafe_allow_html=True)
    st.markdown(
        f"<a class='resource-link' href='{GITHUB}' target='_blank' rel='noopener noreferrer'>"
        "<span>⌘</span><span>GitHub repository</span></a>"
        f"<a class='resource-link' href='{GITHUB}/blob/main/docs/EVAL_REPORT_day11.md' target='_blank' rel='noopener noreferrer'>"
        "<span>▤</span><span>Evaluation report</span></a>"
        f"<a class='resource-link' href='{GITHUB}/blob/main/docs/SECURITY.md' target='_blank' rel='noopener noreferrer'>"
        "<span>◇</span><span>Security notes</span></a>",
        unsafe_allow_html=True,
    )
    st.markdown("<div class='side-section-label'>Session</div>", unsafe_allow_html=True)
    if LIVE_ENABLED:
        left_count = max(0, h.MAX_LIVE_PER_SESSION - st.session_state["live_count"])
        st.markdown(f"<div class='side-status'>● &nbsp; <strong>AI session</strong><br>{left_count} live questions remaining</div>", unsafe_allow_html=True)
    else:
        st.markdown("<div class='side-status'>● &nbsp; <strong>Saved examples available</strong><br>Live AI is currently switched off.</div>", unsafe_allow_html=True)

if DATA_ERROR is not None:
    st.warning("The analytics database could not be opened, so some tabs are limited.")

tab_ask, tab_overview, tab_report, tab_sql, tab_about = st.tabs(
    ["Ask", "Overview", "Report", "SQL", "About"])

# --------------------------------------------------------------------------
# Ask
# --------------------------------------------------------------------------
with tab_ask:
    st.markdown("<div class='page-kicker'>Olist analytics workspace</div>", unsafe_allow_html=True)
    st.header("Ask a question about Olist's orders")
    st.write(SCOPE)

    with st.form("ask_form"):
        question = st.text_input(
            "Your question",
            placeholder="For example: Which five product categories had the highest sales?",
            max_chars=h.MAX_QUESTION_CHARS,
            label_visibility="collapsed",
        )
        submitted = st.form_submit_button("Ask the AI", type="primary",
                                          disabled=not LIVE_ENABLED)
    if not LIVE_ENABLED:
        st.info("Live AI questions are off here. Run a saved example below.")
    st.caption("Your question is sent to Google's Gemini API. Please do not enter personal data.")

    if submitted:
        st.session_state["answer"] = ask_live(question)

    st.markdown("**Saved examples** (fixed SQL, no AI call)")
    example_cols = st.columns(len(DEMO_EXAMPLES))
    for column, example in zip(example_cols, DEMO_EXAMPLES):
        with column:
            if wide_button(example["label"], key=f"ex_{example['label']}"):
                st.session_state["answer"] = run_saved_example(example)

    if st.session_state["answer"] is None and DATA_ERROR is None:
        st.session_state["answer"] = run_saved_example(DEMO_EXAMPLES[0])  # never an empty page

    render_answer(st.session_state["answer"])

# --------------------------------------------------------------------------
# Overview
# --------------------------------------------------------------------------
with tab_overview:
    st.header("Business overview")
    if _monthly is None:
        st.info("The overview needs the analytics database.")
    else:
        good = h.reportable_months(_monthly)
        if good.empty:
            st.info("No reportable months were found.")
        else:
            latest = good.iloc[-1]
            previous = good.iloc[-2] if len(good) > 1 else None

            def pct_change(column):
                if previous is None or column not in good.columns:
                    return None
                old, new = previous[column], latest[column]
                if pd.isna(old) or pd.isna(new) or old == 0:
                    return None
                return f"{(new - old) / old * 100:+.2f}%"

            def pp_change(column):
                if previous is None or column not in good.columns:
                    return None
                old, new = previous[column], latest[column]
                if pd.isna(old) or pd.isna(new):
                    return None
                return f"{(new - old) * 100:+.2f} pp"

            st.write(f"Latest reportable month: **{h.month_label(latest['month'])}**"
                     + (f", compared with {h.month_label(previous['month'])}." if previous is not None else "."))
            columns = st.columns(4)
            columns[0].metric("Delivered GMV", h.format_brl(latest["gmv"]), pct_change("gmv"))
            columns[1].metric("Delivered orders", h.format_count(latest["delivered_orders"]),
                              pct_change("delivered_orders"))
            columns[2].metric("Average order value", h.format_brl(latest["aov"]), pct_change("aov"))
            if "late_rate" in good.columns:
                columns[3].metric("Late delivery rate", h.format_pct(latest["late_rate"]),
                                  pp_change("late_rate"), delta_color="inverse")

            skipped = h.excluded_months(_monthly)
            if skipped:
                st.caption("Left out of the KPIs and the trend: "
                           + ", ".join(f"{m:%b %Y} ({reason})" for m, reason in skipped) + ".")

            st.subheader("Delivered GMV by month")
            trend = good[["month", "gmv"]].rename(columns={"gmv": "value"})
            line = (alt.Chart(trend)
                    .mark_line(point=True, color=MARINE)
                    .encode(x=alt.X("month:T", title=None),
                            y=alt.Y("value:Q", title="Delivered GMV (R$)", axis=alt.Axis(format=",.0f")),
                            tooltip=[alt.Tooltip("month:T", title="Month"),
                                     alt.Tooltip("value:Q", title="Delivered GMV (R$)", format=",.2f")]))
            anomaly_months = []
            for path in sorted(SAMPLES_DIR.glob("*.json")) if SAMPLES_DIR.exists() else []:
                try:
                    anomaly_months += h.anomaly_months_from_report(
                        json.loads(path.read_text(encoding="utf-8")))
                except (OSError, ValueError):
                    continue
            flagged = trend[trend["month"].isin(anomaly_months)]
            chart = line
            if not flagged.empty:
                chart = line + (alt.Chart(flagged)
                                .mark_point(color=AMBER, size=170, filled=True)
                                .encode(x="month:T", y="value:Q"))
            show_chart(chart.properties(height=320))
            if not flagged.empty:
                st.caption("Amber point: a month the report's anomaly detector flagged "
                           "(robust z-score of at least 3.5 against the previous six months).")

            st.subheader("Top product categories by sales")
            if _categories is not None and {"product_category_name", "sales"} <= set(_categories.columns):
                cats = _categories[["product_category_name", "sales"]]
                show_chart(build_chart(cats, {"kind": "bar", "x": "product_category_name", "y": "sales"}))

# --------------------------------------------------------------------------
# Report
# --------------------------------------------------------------------------
with tab_report:
    st.header("Monthly report")
    entries = []
    if SAMPLES_DIR.exists():
        for md_path in sorted(SAMPLES_DIR.glob("*.md")):
            entries.append((h.parse_report_label(md_path.stem), md_path))
    if not entries:
        st.info("No reports were found in reports/samples.")
    else:
        labels = [label for label, _ in entries]
        default = next((i for i, label in enumerate(labels) if "November 2017" in label), 0)
        choice = st.selectbox("Report", labels, index=default)
        md_path = dict(entries)[choice]

        data = None
        raw = read_text(md_path.with_suffix(".json"))
        if raw:
            try:
                data = json.loads(raw)
            except ValueError:
                data = None
        snapshot = ((data or {}).get("monthly_facts") or {}).get("kpi_snapshot")

        if snapshot:
            if snapshot.get("low_volume"):
                st.warning("This month has very few orders, so most figures are not representative. "
                           "It is kept as an example of how the report handles an edge case.")
            kpi_rows = h.report_kpi_rows(snapshot)
            for start in range(0, len(kpi_rows), 3):
                metric_columns = st.columns(3)
                for column, row in zip(metric_columns, kpi_rows[start:start + 3]):
                    column.metric(row["label"], row["value"], row["delta"],
                                  delta_color=row["delta_color"])
            st.caption("Changes are against the previous month. Late delivery and cancellation "
                       "rates are shown in percentage points; lower is better.")
            if (data or {}).get("narrative_source"):
                st.caption(f"Narrative written by: {data['narrative_source']}. All figures come "
                           "from the report's fact registry.")
        st.divider()
        st.markdown(read_text(md_path) or "This report could not be read.")

# --------------------------------------------------------------------------
# SQL
# --------------------------------------------------------------------------
with tab_sql:
    st.header("Run your own SQL")
    st.write("Read-only SELECT queries on the four analytics tables. The same checks "
             "and limits apply as for the AI's SQL.")
    try:
        with st.expander("Tables and columns"):
            for table, columns_df in load_table_columns().items():
                st.markdown(f"**{table}**")
                st.dataframe(columns_df, hide_index=True)
    except Exception:  # noqa: BLE001
        st.caption("Column list unavailable.")

    sql_text = st.text_area(
        "SQL", height=140,
        placeholder="SELECT month, gmv FROM monthly_kpis ORDER BY month DESC LIMIT 12",
        max_chars=2000, label_visibility="collapsed")
    if st.button("Run SQL", type="primary"):
        wait = h.SQL_COOLDOWN_SECONDS - (time.time() - st.session_state["last_sql_ts"])
        if not sql_text.strip():
            st.warning("Type a query first.")
        elif wait > 0:
            st.warning(f"Please wait {int(wait) + 1} more seconds.")
        else:
            st.session_state["last_sql_ts"] = time.time()
            ok, message = validate_sql(sql_text)
            if not ok:
                st.warning(f"This query was blocked before it ran. Reason: {h.shorten_error(message)}")
            else:
                final_sql = enforce_limit(sql_text)
                try:
                    with st.spinner("Running..."):
                        result, seconds = execute_sql(final_sql)
                    st.success(f"{len(result):,} rows in {seconds:.2f}s.")
                    show_df(display_frame(result))
                    with st.expander("SQL that ran"):
                        st.code(final_sql, language="sql")
                except Exception as exc:  # noqa: BLE001
                    st.warning("The query passed the checks but could not run. "
                               + h.shorten_error(str(exc)))

# --------------------------------------------------------------------------
# About
# --------------------------------------------------------------------------
with tab_about:
    st.header("About this project")
    st.write("A portfolio project that turns a plain-English business question into SQL, checks "
             "that SQL, runs it on a read-only database and shows the result with its evidence.")

    st.subheader("How an answer is produced")
    st.markdown(
        "1. Raw order files are cleaned, then checked by 57 automated data-quality checks.\n"
        "2. Four analytics tables are built from the clean data.\n"
        "3. The AI sees only those four tables and the written metric definitions.\n"
        "4. Its SQL is parsed and checked, then runs on a read-only copy with a row cap and a time limit.\n"
        "5. The headline is computed from the result table by code."
    )

    st.subheader("How well does it work?")
    st.write("The frozen challenge benchmark has 24 questions: 17 are scored by comparing the "
             "result table to a hand-written answer, and 7 test clarification and refusal behaviour.")
    scores = pd.DataFrame({
        "label": ["First scoring rule (5 of 17)", "Corrected scoring rule (15 of 17)"],
        "rate": [29.4, 88.2], "low": [13.3, 65.7], "high": [53.1, 96.7],
    })
    base = alt.Chart(scores).encode(y=alt.Y("label:N", title=None, sort=None))
    interval = base.mark_rule(color=INK, strokeWidth=3).encode(
        x=alt.X("low:Q", title="Correct answers (%), with 95% interval",
                scale=alt.Scale(domain=[0, 100])), x2="high:Q")
    dots = base.mark_point(color=MARINE, filled=True, size=140).encode(
        x="rate:Q", tooltip=["label", "rate", "low", "high"])
    show_chart((interval + dots).properties(height=130))
    st.markdown(
        "- The scoring rule was changed after the first results were seen, so both are shown. "
        "The first rule wrongly failed answers that had different column names.\n"
        "- Both misses were ranking questions where the rows came back in the wrong order.\n"
        "- The seven behaviour questions (ambiguous or unanswerable) were graded by the author "
        "against a rubric written first. All seven were acceptable.\n"
        "- No improvement loop was run. With 17 scored questions the interval is wide: "
        "treat the result as a sign the approach works, not as a guarantee."
    )

    st.subheader("Data quality")
    st.write("57 automated checks: 55 passed, 2 raised warnings, none failed. The warnings are "
             "166 orders whose carrier handoff is dated before purchase, and 8 delivered orders "
             "with no delivery date. Both are documented and the rows are kept.")

    st.subheader("Limits you should know about")
    st.markdown(
        "- SQL can pass every check and still answer the wrong question. Read the SQL shown with each answer.\n"
        "- The data ends in 2018, and the last months are incomplete or very small.\n"
        "- Findings show associations, not causes.\n"
        "- The AI runs on a free API tier, so live questions can be paused. Saved examples still run."
    )

    st.subheader("Data and privacy")
    st.write("Data: Olist Brazilian E-Commerce Public Dataset on Kaggle, used under CC BY-NC-SA 4.0 "
             "(attribution, non-commercial, share-alike). Check the licence on the dataset's "
             "Kaggle page. Questions typed into the Ask tab are sent to Google's Gemini API.")
    st.markdown(f"Source code and documentation: [{GITHUB}]({GITHUB})")
