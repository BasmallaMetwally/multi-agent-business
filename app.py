"""
Streamlit UI: upload a dataset (+ optional report) and watch the four
agents work through it live, then explore an interactive dashboard and
download either the Markdown report or a polished standalone HTML
workpaper.

Run with: streamlit run app.py
"""
from __future__ import annotations

import tempfile
import os
import shutil
from pathlib import Path

import streamlit as st

from config import settings
from graph.orchestrator import build_graph
from llm.claude_llm import ClaudeLLM
from llm.mock_llm import MockLLM
from reporting.dashboard_charts import build_dashboard_figures, kpi_cards
from reporting.html_report import render_html_report
from observability import configure_observability
from security import RateLimiter, RedisRateLimiter, load_users, verify_password
from tools.rag_tool import ReportIndex
from tools.sql_tool import Dataset

st.set_page_config(page_title="Multi-Agent Business Consultant", page_icon="\U0001f4ca", layout="wide")

@st.cache_resource
def _get_rate_limiter() -> RateLimiter:
    if settings.redis_url:
        return RedisRateLimiter(settings.redis_url, settings.rate_limit_requests, settings.rate_limit_window_seconds)
    return RateLimiter(settings.rate_limit_requests, settings.rate_limit_window_seconds)


_rate_limiter = _get_rate_limiter()
configure_observability(settings.sentry_dsn)


def _require_access() -> str:
    if settings.sso_user_header:
        headers = st.context.headers
        username = headers.get(settings.sso_user_header)
        roles = headers.get(settings.sso_role_header, "").lower().split(",")
        role = "admin" if "admin" in roles else "analyst" if "analyst" in roles else "viewer"
        if username and role in {"analyst", "admin"}:
            return username
        st.error("Your SSO account is not authorized to run analyses.")
        st.stop()
    if not settings.auth_required:
        return "anonymous"
    try:
        users = load_users(settings.app_users_json)
    except ValueError:
        st.error("Authentication configuration is invalid.")
        st.stop()
    if not users:
        st.error("Authentication is enabled but no users are configured.")
        st.stop()
    if "user" not in st.session_state:
        with st.form("sign-in"):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in")
        if submitted:
            account = users.get(username, {})
            if verify_password(password, account.get("password_hash", "")):
                st.session_state["user"] = username
                st.session_state["role"] = account.get("role", "viewer")
                st.rerun()
            st.error("Invalid username or password.")
        st.stop()
    if st.session_state.get("role") not in {"analyst", "admin"}:
        st.error("Your role does not allow running analyses.")
        st.stop()
    return st.session_state["user"]


current_user = _require_access()

st.markdown(
    """
    <style>
    .stApp { background-color: #F2F4F1; }
    div[data-testid="stMetric"] {
        background: #FFFFFF; border: 1px solid #CDD3C9; border-radius: 6px;
        padding: 12px 16px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("\U0001f4ca Multi-Agent Business Consultant")
st.caption(
    "Data Analyst \u00b7 Financial Analyst \u00b7 Marketing Analyst \u00b7 Report Writer "
    "\u2014 powered by LangGraph + Claude"
)

with st.sidebar:
    st.header("1. Upload")
    data_file = st.file_uploader("Dataset (CSV or XLSX)", type=["csv", "xlsx", "xls"])
    report_file = st.file_uploader("Report (PDF or TXT) \u2014 optional", type=["pdf", "txt"])

    st.header("2. Mode")
    has_key = bool(settings.anthropic_api_key)
    demo_mode = st.toggle(
        "Demo mode (no API key needed)",
        value=not has_key,
        help="Runs the full pipeline for real, but fakes the written analysis instead of calling Claude.",
    )
    if not has_key and not demo_mode:
        st.warning("No ANTHROPIC_API_KEY found. Add one to .env, or leave Demo mode on.")

    run_clicked = st.button("Run analysis", type="primary", disabled=data_file is None)


def _save_upload(uploaded_file, run_dir: Path) -> str:
    suffix = Path(uploaded_file.name).suffix
    path = run_dir / f"upload-{len(list(run_dir.iterdir()))}{suffix}"
    path.write_bytes(uploaded_file.getvalue())
    return str(path)


def _validate_upload_size(uploaded_file) -> str | None:
    if uploaded_file is None:
        return None
    max_bytes = settings.max_upload_mb * 1024 * 1024
    if uploaded_file.size > max_bytes:
        return f"{uploaded_file.name} exceeds the {settings.max_upload_mb} MB upload limit."
    return None


def _usage_line(llm, demo: bool) -> str:
    if demo:
        return "Demo mode \u2014 no tokens used, $0.00"
    cost = llm.cost_estimate_usd()
    return (
        f"{llm.total_input_tokens:,} in / {llm.total_output_tokens:,} out tokens "
        f"\u00b7 ~${cost:.4f} (model: {settings.model})"
    )


if run_clicked and data_file is not None:
    upload_error = _validate_upload_size(data_file) or _validate_upload_size(report_file)
    if upload_error:
        st.error(upload_error)
    else:
        run_dir: Path | None = None
        try:
            if not _rate_limiter.allow(current_user):
                st.error("Analysis limit reached. Please try again later.")
                st.stop()
            upload_root = Path(settings.upload_dir)
            upload_root.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(upload_root, 0o700)
            run_dir = Path(tempfile.mkdtemp(prefix="run-", dir=upload_root))
            os.chmod(run_dir, 0o700)
            data_path = _save_upload(data_file, run_dir)
            report_path = _save_upload(report_file, run_dir) if report_file is not None else None

            llm = (
                MockLLM()
                if demo_mode
                else ClaudeLLM(settings.anthropic_api_key, settings.model, settings.max_tokens)
            )
            dataset = Dataset.from_file(data_path)
            report_index = ReportIndex.from_file(report_path) if report_path else ReportIndex([])
            st.session_state["dataset_df"] = dataset.df
            st.session_state["dataset_name"] = data_file.name

            graph = build_graph(llm, dataset, report_index)
            initial_state = {
                "dataset_schema": dataset.schema_description(),
                "dataset_preview": dataset.preview(),
                "phase": "chain",
                "discussion_round": 0,
                "log": [],
            }
            status_box = st.status("Running the agent panel...", expanded=True)
            final_state: dict = {"log": []}
            for step in graph.stream(initial_state, config={"recursion_limit": 50}, stream_mode="updates"):
                _node_name, update = next(iter(step.items()))
                for line in update.get("log", []):
                    status_box.write(line)
                for key, value in update.items():
                    if key == "log":
                        final_state["log"] = final_state.get("log", []) + value
                    else:
                        final_state[key] = value
            status_box.update(label="Done", state="complete")
            st.session_state["final_state"] = final_state
            st.session_state["usage_line"] = _usage_line(llm, demo_mode)
            st.session_state["mode_label"] = "Demo mode (offline)" if demo_mode else f"Generated by {settings.model}"
        except Exception:  # UI boundary: do not expose parser/API internals to the user
            st.error("Analysis could not be completed. Check the uploaded files and API settings, then try again.")
        finally:
            if run_dir is not None:
                shutil.rmtree(run_dir, ignore_errors=True)

if "final_state" in st.session_state:
    final_state = st.session_state["final_state"]
    dataset_df = st.session_state.get("dataset_df")
    dataset_name = st.session_state.get("dataset_name", "dataset.csv")
    usage_line = st.session_state.get("usage_line", "")

    st.info(f"\U0001f4b0 {usage_line}")
    quality = final_state.get("report_quality")
    if quality:
        st.caption(
            f"Report quality: {quality['score']}/100 · "
            f"{quality['recommendation_count']} recommendations · "
            f"evidence attached: {'yes' if quality['has_evidence'] else 'no'}"
        )
    if final_state.get("agent_metrics"):
        with st.expander("Run metrics"):
            st.dataframe(final_state["agent_metrics"], hide_index=True)

    tabs = st.tabs(
        [
            "\U0001f4c8 Dashboard",
            "\U0001f4c4 Final Report",
            "\U0001f9ee Data",
            "\U0001f4b0 Financial",
            "\U0001f4e3 Marketing",
            "\U0001f4ac Discussion",
        ]
    )

    with tabs[0]:
        if dataset_df is not None:
            cards = kpi_cards(dataset_df)
            cols = st.columns(len(cards))
            for col, card in zip(cols, cards):
                col.metric(card["label"], card["value"])

            figures = build_dashboard_figures(dataset_df)
            if figures:
                chart_cols = st.columns(2)
                for i, (name, fig) in enumerate(figures.items()):
                    with chart_cols[i % 2]:
                        st.plotly_chart(fig, width="stretch", key=f"chart_{name}")
            else:
                st.caption("Not enough structure in this dataset to auto-chart (need at least one numeric + one categorical column).")

            with st.expander("Dataset schema & preview"):
                st.text(Dataset(dataset_df).schema_description())
                st.dataframe(dataset_df.head(20))

    with tabs[1]:
        st.markdown(final_state.get("final_report", "_No report generated._"))
        html_report = render_html_report(
            final_state.get("final_report", ""),
            dataset_name=dataset_name,
            dataset_df=dataset_df,
            mode_label=st.session_state.get("mode_label", ""),
            usage_line=usage_line,
        )
        dl_cols = st.columns(2)
        dl_cols[0].download_button(
            "\u2b07\ufe0f Download report.md", final_state.get("final_report", ""), file_name="report.md"
        )
        dl_cols[1].download_button(
            "\u2b07\ufe0f Download report.html (polished workpaper)",
            html_report,
            file_name="report.html",
            mime="text/html",
        )
    with tabs[2]:
        st.markdown(final_state.get("data_findings", ""))
    with tabs[3]:
        st.markdown(final_state.get("financial_findings", ""))
    with tabs[4]:
        st.markdown(final_state.get("marketing_findings", ""))
    with tabs[5]:
        st.markdown(final_state.get("discussion_notes", ""))
        with st.expander("Full run log"):
            for line in final_state.get("log", []):
                st.text(line)
else:
    st.info("Upload a dataset in the sidebar to get started. A sample dataset is in `data/sample_sales.csv`.")
