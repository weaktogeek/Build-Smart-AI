"""Tests for mcp_server/client.py - the wrapper the Streamlit app calls.

Unlike test_mcp_filesystem_integration.py (which points a hand-built
server subprocess at a temp workspace to test the protocol itself), these
exercise the actual shipped client functions against the app's real
configured workspace directories, then clean up after themselves. This
is what actually proves app.py's calls into this module will work.
"""

from __future__ import annotations

import pytest

from config.settings import get_settings
from mcp_server.client import (
    McpToolError,
    list_uploaded_reports,
    read_uploaded_report,
    save_generated_report,
    save_uploaded_report,
)

pytestmark = pytest.mark.integration

_TEST_UPLOAD_NAME = "buildsmart_test_upload_do_not_commit.txt"
_TEST_OUTPUT_NAME = "buildsmart_test_output_do_not_commit.md"


def _cleanup() -> None:
    settings = get_settings()
    for directory, name in (
        (settings.uploads_dir, _TEST_UPLOAD_NAME),
        (settings.output_dir, _TEST_OUTPUT_NAME),
    ):
        path = directory / name
        if path.exists():
            path.unlink()


def test_save_and_read_uploaded_report_round_trip() -> None:
    _cleanup()
    try:
        content = b"Daily report: contractor shortage on-site."
        saved_path = save_uploaded_report(_TEST_UPLOAD_NAME, content)
        assert _TEST_UPLOAD_NAME in saved_path

        read_back = read_uploaded_report(_TEST_UPLOAD_NAME)
        assert read_back == content.decode("utf-8")

        assert _TEST_UPLOAD_NAME in list_uploaded_reports()
    finally:
        _cleanup()


def test_save_generated_report() -> None:
    _cleanup()
    try:
        saved_path = save_generated_report(_TEST_OUTPUT_NAME, "# Report\n\nAll clear.")
        assert _TEST_OUTPUT_NAME in saved_path

        settings = get_settings()
        written = (settings.output_dir / _TEST_OUTPUT_NAME).read_text(encoding="utf-8")
        assert "All clear." in written
    finally:
        _cleanup()


def test_reading_nonexistent_report_raises_mcp_tool_error() -> None:
    # Proves the real server-side FileNotFoundError genuinely propagates
    # back through the MCP protocol as an error result, which the client
    # wraps in McpToolError - not just that McpToolError exists as a type.
    with pytest.raises(McpToolError):
        read_uploaded_report("buildsmart_definitely_does_not_exist.txt")
