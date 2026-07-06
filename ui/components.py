"""Reusable Streamlit rendering functions for the BuildSmart AI UI."""

from __future__ import annotations

import streamlit as st
from streamlit.runtime.uploaded_file_manager import UploadedFile

from agents.coordinator import AnalysisResult
from config.settings import Settings


def render_header() -> None:
    st.title("🏗️ BuildSmart AI")
    st.caption("Multi-Agent Construction Project Intelligence Assistant")


def render_sidebar_status(settings: Settings) -> None:
    with st.sidebar:
        st.subheader("⚙️ System Status")
        st.write(f"**Model:** `{settings.model_name}`")

        if settings.has_valid_api_key():
            st.success("Google API key configured")
        else:
            st.warning("GOOGLE_API_KEY not set - agents will not run in Phase 3+")

        st.divider()
        st.caption("**Allowed file types**")
        st.code(", ".join(settings.allowed_extensions), language=None)
        st.caption(f"**Max upload size:** {settings.max_upload_mb} MB")


def render_upload_section(settings: Settings) -> UploadedFile | None:
    st.subheader("📤 Upload Report")
    extensions = [ext.lstrip(".") for ext in settings.allowed_extensions]
    return st.file_uploader(
        "Upload a construction project report",
        type=extensions,
        accept_multiple_files=False,
        help=(
            f"Allowed types: {', '.join(settings.allowed_extensions)} "
            f"- max {settings.max_upload_mb} MB"
        ),
    )


_HEALTH_ICONS = {"On Track": "🟢", "At Risk": "🟡", "Critical": "🔴"}


@st.cache_data(ttl=10, show_spinner=False)
def _list_all_reports() -> dict[str, list[str]]:
    """List sample, uploaded, and generated reports via the MCP server, cached briefly.

    Every Streamlit widget interaction reruns the whole script, and each
    MCP call spawns a subprocess - without caching, just rendering the
    page would spawn a fresh server process on every click. A short TTL
    keeps listings reasonably fresh (e.g. after a new upload) without
    paying that cost on every rerun. All three directories are listed in
    one batched call (one subprocess, not three).
    """
    from mcp_server.client import list_reports_multi

    return list_reports_multi(["sample_reports", "uploads", "output"])


def render_saved_report_picker() -> tuple[str, str] | None:
    """Render a picker over MCP-server-listed sample and previously uploaded reports.

    Returns the selected ``(directory, filename)`` pair, or ``None`` if the
    user hasn't chosen anything (or picked the placeholder option).
    """
    from mcp_server.client import McpToolError

    st.subheader("📁 Or Analyze a Stored Report")
    st.caption("Sample reports and previously uploaded reports, listed via the MCP filesystem server.")

    refresh_col, _ = st.columns([1, 4])
    if refresh_col.button("🔄 Refresh list", help="Re-list reports (e.g. after a new upload)."):
        _list_all_reports.clear()

    try:
        listings = _list_all_reports()
    except McpToolError as exc:
        st.warning(f"Could not reach the MCP filesystem server: {exc}")
        return None

    options: list[tuple[str, str]] = [("sample_reports", name) for name in listings["sample_reports"]]
    options += [("uploads", name) for name in listings["uploads"]]

    if not options:
        st.caption("No stored reports available yet.")
        return None

    labels = ["-- Select a report --"] + [f"[{directory}] {name}" for directory, name in options]
    choice = st.selectbox("Stored reports", labels, label_visibility="collapsed")

    if choice == labels[0]:
        return None
    return options[labels.index(choice) - 1]


def render_report_history() -> None:
    """Render a browser over previously generated reports saved to output/."""
    from mcp_server.client import McpToolError, read_report

    st.subheader("📜 Report History")
    st.caption("Previously generated reports, saved to the workspace via the MCP filesystem server.")

    try:
        generated_reports = _list_all_reports()["output"]
    except McpToolError as exc:
        st.warning(f"Could not reach the MCP filesystem server: {exc}")
        return

    if not generated_reports:
        st.caption("No reports generated yet.")
        return

    labels = ["-- Select a past report --"] + sorted(generated_reports, reverse=True)
    choice = st.selectbox("Past reports", labels, label_visibility="collapsed", key="report_history_select")

    if choice == labels[0]:
        return

    try:
        content = read_report(choice, directory="output")
    except McpToolError as exc:
        st.warning(f"Could not read '{choice}': {exc}")
        return

    with st.expander(f"Preview: {choice}", expanded=True):
        st.markdown(content)
    st.download_button("Download this report", data=content, file_name=choice, mime="text/markdown")


def render_results(result: AnalysisResult) -> None:
    st.subheader("📊 Analysis Results")
    st.caption(f"Report: {result.report_name} · Generated {result.generated_at}")

    health_color = _HEALTH_ICONS.get(result.overall_health, "⚪")
    st.markdown(f"### {health_color} Overall Project Health: {result.overall_health}")

    tab_labels = [
        "Executive Summary",
        "Risks",
        "Safety",
        "Schedule",
        "Cost",
        "Recommendations",
    ]
    tab_content = [
        result.executive_summary,
        result.risks,
        result.safety_findings,
        result.schedule_analysis,
        result.cost_analysis,
        result.recommendations,
    ]

    for tab, content in zip(st.tabs(tab_labels), tab_content):
        with tab:
            st.markdown(content)


def render_download_section(result: AnalysisResult) -> None:
    st.subheader("⬇️ Download Report")
    safe_name = result.report_name.rsplit(".", 1)[0]
    st.download_button(
        label="Download Markdown Report",
        data=result.markdown_report,
        file_name=f"buildsmart_report_{safe_name}.md",
        mime="text/markdown",
        use_container_width=False,
    )
