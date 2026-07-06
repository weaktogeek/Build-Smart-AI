"""BuildSmart AI - Streamlit entry point.

Phase 7 status: generated reports are saved under a timestamped filename
(so re-analyzing the same report doesn't clobber its previous output)
and can be browsed back via the Report History section. Every upload is
validated by ``security.validator`` (extension whitelist, size limit,
content-vs-extension sniffing) and every report's text - whether freshly
uploaded or loaded from storage - is scanned by ``security.prompt_guard``
before it ever reaches an LLM agent. Uploads and generated reports are
saved through the MCP filesystem server (see ``mcp_server/``) rather than
directly via ``open()`` - all such I/O is restricted to the workspace
directories. Analysis itself runs on the real Google ADK multi-agent
pipeline (see ``agents/coordinator.py``).
"""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from agents.coordinator import CoordinatorAgent
from config.settings import get_settings
from mcp_server.client import McpToolError, read_report, save_generated_report, save_uploaded_report
from security.prompt_guard import detect_prompt_injection
from security.validator import validate_upload
from ui.components import (
    render_download_section,
    render_header,
    render_report_history,
    render_results,
    render_saved_report_picker,
    render_sidebar_status,
    render_upload_section,
)
from utils.file_reader import UnsupportedFileTypeError, extract_text
from utils.logging_config import get_logger, setup_logging

logger = get_logger(__name__)


def _check_prompt_injection(report_text: str, source_name: str) -> bool:
    """Return True if it's safe to proceed with analysis.

    Shows a blocking st.error (and logs the match) otherwise. Applied to
    every entry point into analysis - fresh uploads and stored/sample
    reports alike - since a check that only guards one path is a
    bypassable illusion of security, not real security.
    """
    result = detect_prompt_injection(report_text)
    if not result.is_suspicious:
        return True

    logger.warning("Blocked '%s': prompt injection patterns detected: %s", source_name, result.matched_snippets)
    flagged = ", ".join(f"'{snippet}'" for snippet in result.matched_snippets)
    st.error(
        "This report was blocked before analysis: it contains phrasing that looks like an "
        f"attempt to override the AI agents' instructions ({flagged}). If this is a false "
        "positive, rephrase the flagged section and try again."
    )
    return False


def _persist_upload_best_effort(filename: str, content: bytes) -> None:
    """Save an uploaded report via the MCP server. Non-fatal if it fails."""
    try:
        save_uploaded_report(filename, content)
    except McpToolError:
        logger.exception("Failed to persist uploaded report '%s' via MCP server", filename)
        st.caption("⚠️ Could not save this upload to the workspace via the MCP server, but analysis will continue.")


def _persist_output_best_effort(filename: str, markdown_content: str) -> None:
    """Save the generated report via the MCP server. Non-fatal if it fails."""
    try:
        saved_path = save_generated_report(filename, markdown_content)
    except McpToolError:
        logger.exception("Failed to persist generated report '%s' via MCP server", filename)
    else:
        st.caption(f"💾 Report also saved to the workspace via the MCP server: `{saved_path}`")


def _run_analysis(report_text: str, report_name: str):
    """Run the multi-agent pipeline, returning None (and showing st.error) on failure.

    Failures here are almost always live-LLM issues (missing/invalid API
    key, rate limits, network errors) rather than bugs in this app, so they
    are surfaced as a clean message instead of a raw traceback.
    """
    coordinator = CoordinatorAgent()
    with st.status("Running multi-agent analysis...", expanded=True) as status:

        def on_progress(stage: str) -> None:
            status.write(f"- {stage}")

        try:
            result = coordinator.run(report_text=report_text, report_name=report_name, on_progress=on_progress)
        except Exception as exc:
            status.update(label="Analysis failed", state="error", expanded=True)
            logger.exception("Coordinator run failed for '%s'", report_name)
            st.error(f"Analysis failed: {exc}")
            return None

        status.update(label="Analysis complete", state="complete", expanded=False)
        stamp = result.generated_at.replace(" ", "_").replace(":", "")
        output_filename = f"buildsmart_report_{Path(report_name).stem}_{stamp}.md"
        _persist_output_best_effort(output_filename, result.markdown_report)
    return result


def _handle_fresh_upload(uploaded_file, settings) -> None:
    raw_bytes = uploaded_file.getvalue()
    validation = validate_upload(
        uploaded_file.name,
        raw_bytes,
        max_size_mb=settings.max_upload_mb,
        allowed_extensions=settings.allowed_extensions,
    )
    if not validation.is_valid:
        st.error(validation.error_message)
        logger.warning("Rejected upload '%s': %s", uploaded_file.name, validation.error_message)
        return

    try:
        report_text = extract_text(raw_bytes, uploaded_file.name)
    except UnsupportedFileTypeError as exc:
        st.error(str(exc))
        logger.exception("Failed to extract text from '%s'", uploaded_file.name)
        return

    if not report_text.strip():
        st.error("The uploaded file appears to be empty or unreadable.")
        return

    # Persisted regardless of the injection check below, so a blocked
    # attempt is still recorded in the workspace rather than vanishing
    # silently - the analysis step is what gets blocked, not the record.
    _persist_upload_best_effort(uploaded_file.name, raw_bytes)

    if not _check_prompt_injection(report_text, uploaded_file.name):
        return

    result = _run_analysis(report_text, uploaded_file.name)
    if result is not None:
        st.session_state["analysis_result"] = result


def _handle_stored_report(directory: str, filename: str) -> None:
    try:
        report_text = read_report(filename, directory=directory)
    except McpToolError as exc:
        st.error(f"Could not read '{filename}' via the MCP server: {exc}")
        return

    if not _check_prompt_injection(report_text, filename):
        return

    result = _run_analysis(report_text, filename)
    if result is not None:
        st.session_state["analysis_result"] = result


def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    settings.ensure_directories()

    st.set_page_config(page_title="BuildSmart AI", page_icon="🏗️", layout="wide")

    render_header()
    render_sidebar_status(settings)

    uploaded_file = render_upload_section(settings)
    analyze_upload_clicked = st.button("🔍 Analyze Report", disabled=uploaded_file is None, type="primary")

    st.divider()
    selected_report = render_saved_report_picker()
    analyze_stored_clicked = st.button("🔍 Analyze Selected Report", disabled=selected_report is None)

    if uploaded_file is not None and analyze_upload_clicked:
        _handle_fresh_upload(uploaded_file, settings)
    elif selected_report is not None and analyze_stored_clicked:
        directory, filename = selected_report
        _handle_stored_report(directory, filename)

    result = st.session_state.get("analysis_result")
    if result is not None:
        render_results(result)
        render_download_section(result)

    st.divider()
    render_report_history()


if __name__ == "__main__":
    main()
