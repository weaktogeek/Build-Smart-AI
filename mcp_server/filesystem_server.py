"""MCP Filesystem Server for BuildSmart AI.

Exposes construction-report file I/O as MCP tools, restricted entirely to
the application's workspace directories (``uploads/``, ``output/``,
``sample_reports/``) - no tool call can read or write anywhere else on
disk, regardless of what path a client passes in.

Run standalone (e.g. for inspection with the MCP CLI):

    python -m mcp_server.filesystem_server

In the app, ``mcp_server/client.py`` launches this same module as a
subprocess over stdio and calls its tools - all uploaded-report reads and
generated-report writes flow through here rather than through direct
``open()`` calls elsewhere in the codebase.
"""

from __future__ import annotations

import base64
import sys
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel

from config.settings import get_settings
from utils.logging_config import get_logger, setup_logging

logger = get_logger(__name__)

mcp = FastMCP(
    name="buildsmart-filesystem",
    instructions=(
        "Provides restricted, workspace-scoped filesystem access for BuildSmart AI "
        "construction reports: list/read uploaded reports, and save generated reports."
    ),
)

DirectoryKey = Literal["uploads", "output", "sample_reports"]


class SaveResult(BaseModel):
    """Result of a file-write tool call."""

    path: str
    bytes_written: int


class ReportList(BaseModel):
    """Result of a directory-listing tool call."""

    directory: str
    filenames: list[str]


def _directory_for(key: DirectoryKey) -> Path:
    settings = get_settings()
    mapping = {
        "uploads": settings.uploads_dir,
        "output": settings.output_dir,
        "sample_reports": settings.sample_reports_dir,
    }
    directory = mapping[key]
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def _safe_path(directory_key: DirectoryKey, filename: str) -> Path:
    """Resolve ``filename`` inside the given workspace directory, or raise.

    Rejects any filename containing path separators (so a client cannot
    even attempt "../../secret") and, as a second independent check,
    rejects the resolved path if it ever ends up outside the target
    directory (defense in depth against symlinks or OS path quirks).
    """
    if not filename or Path(filename).name != filename:
        raise PermissionError(f"Invalid filename (must not contain path separators): {filename!r}")

    base_dir = _directory_for(directory_key).resolve()
    candidate = (base_dir / filename).resolve()

    if not candidate.is_relative_to(base_dir):
        raise PermissionError(f"Access outside the '{directory_key}' workspace directory is not allowed.")

    return candidate


@mcp.tool()
def list_reports(directory: DirectoryKey = "uploads") -> ReportList:
    """List report filenames available in a workspace directory.

    Args:
        directory: Which workspace directory to list: "uploads" (reports a
            user has submitted), "output" (previously generated BuildSmart
            AI reports), or "sample_reports" (bundled example reports).
    """
    base_dir = _directory_for(directory)
    filenames = sorted(p.name for p in base_dir.iterdir() if p.is_file() and not p.name.startswith("."))
    return ReportList(directory=directory, filenames=filenames)


@mcp.tool()
def read_report(filename: str, directory: DirectoryKey = "uploads") -> str:
    """Read a report's text content from a workspace directory.

    Args:
        filename: Bare filename (no path separators) of the report to read.
        directory: Which workspace directory to read from.
    """
    path = _safe_path(directory, filename)
    if not path.is_file():
        raise FileNotFoundError(f"No such report: '{filename}' in '{directory}'")
    return path.read_text(encoding="utf-8", errors="replace")


@mcp.tool()
def save_upload(filename: str, content_base64: str) -> SaveResult:
    """Save an uploaded report's raw bytes into the uploads workspace directory.

    Args:
        filename: Bare filename (no path separators) to save as.
        content_base64: The file's raw bytes, base64-encoded (MCP tool
            arguments are JSON, so binary content is transported as text).
    """
    path = _safe_path("uploads", filename)
    raw_bytes = base64.b64decode(content_base64)
    path.write_bytes(raw_bytes)
    logger.info("Saved uploaded report '%s' (%d bytes)", filename, len(raw_bytes))
    return SaveResult(path=str(path), bytes_written=len(raw_bytes))


@mcp.tool()
def save_output_report(filename: str, content: str) -> SaveResult:
    """Save a generated BuildSmart AI report into the output workspace directory.

    Args:
        filename: Bare filename (no path separators) to save as.
        content: The report's Markdown text content.
    """
    path = _safe_path("output", filename)
    encoded = content.encode("utf-8")
    path.write_bytes(encoded)
    logger.info("Saved generated report '%s' (%d bytes)", filename, len(encoded))
    return SaveResult(path=str(path), bytes_written=len(encoded))


if __name__ == "__main__":
    settings = get_settings()
    # stdout is reserved for the MCP JSON-RPC stream over stdio - logs must go to stderr.
    setup_logging(settings.log_level, stream=sys.stderr)
    mcp.run(transport="stdio")
