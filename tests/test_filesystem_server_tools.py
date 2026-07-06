"""In-process tests for the MCP filesystem server's tool functions.

``@mcp.tool()`` returns the original function unchanged, so these call the
tools directly as plain Python functions - fast, and independent of the
stdio transport (which is covered separately in
test_mcp_filesystem_integration.py).
"""

from __future__ import annotations

import base64

import pytest

import mcp_server.filesystem_server as server
from config.settings import Settings


@pytest.fixture(autouse=True)
def _isolated_workspace(tmp_path, monkeypatch):
    """Point the server at a throwaway workspace for every test in this file."""
    settings = Settings(
        _env_file=None,  # type: ignore[call-arg]
        BUILDSMART_UPLOADS_DIR=str(tmp_path / "uploads"),
        BUILDSMART_OUTPUT_DIR=str(tmp_path / "output"),
        BUILDSMART_SAMPLE_REPORTS_DIR=str(tmp_path / "sample_reports"),
    )
    monkeypatch.setattr(server, "get_settings", lambda: settings)
    return settings


def test_save_and_read_upload_round_trip() -> None:
    content = b"Daily report: concrete delivery delayed."
    save_result = server.save_upload("report.txt", base64.b64encode(content).decode("ascii"))

    assert save_result.bytes_written == len(content)

    read_back = server.read_report("report.txt", directory="uploads")
    assert read_back == content.decode("utf-8")


def test_save_output_report_writes_markdown() -> None:
    save_result = server.save_output_report("summary.md", "# Report\n\nAll good.")

    assert save_result.bytes_written > 0
    read_back = server.read_report("summary.md", directory="output")
    assert "# Report" in read_back


def test_list_reports_reflects_saved_files() -> None:
    server.save_upload("a.txt", base64.b64encode(b"a").decode("ascii"))
    server.save_upload("b.txt", base64.b64encode(b"b").decode("ascii"))

    listing = server.list_reports(directory="uploads")

    assert listing.directory == "uploads"
    assert listing.filenames == ["a.txt", "b.txt"]


def test_list_reports_excludes_dotfiles() -> None:
    # Regression test: .gitkeep (used to keep empty dirs tracked in git)
    # was showing up as a selectable "report" in the UI picker.
    server.save_upload("real_report.txt", base64.b64encode(b"content").decode("ascii"))
    uploads_dir = server._directory_for("uploads")
    (uploads_dir / ".gitkeep").write_text("")

    listing = server.list_reports(directory="uploads")

    assert listing.filenames == ["real_report.txt"]


def test_read_missing_report_raises() -> None:
    with pytest.raises(FileNotFoundError):
        server.read_report("does_not_exist.txt", directory="uploads")


@pytest.mark.parametrize(
    "malicious_filename",
    [
        "../secret.txt",
        "../../etc/passwd",
        "sub/dir/report.txt",
        "/etc/passwd",
    ],
)
def test_path_traversal_attempts_are_rejected(malicious_filename: str) -> None:
    with pytest.raises(PermissionError):
        server._safe_path("uploads", malicious_filename)


def test_safe_path_accepts_plain_filename(tmp_path) -> None:
    path = server._safe_path("uploads", "legit_report.txt")
    assert path.name == "legit_report.txt"
    assert path.parent.exists()
