"""Synchronous client for BuildSmart AI's MCP filesystem server.

Streamlit's script runner executes synchronously on each rerun, so this
wraps the async MCP client session behind a small synchronous API using
``asyncio.run()`` per call - the same pattern used for the ADK ``Runner``
in ``agents/coordinator.py``. Each call spawns the server fresh as a
short-lived subprocess over stdio; for this app's request volume (one
analysis at a time, triggered by a human click) that simplicity is worth
more than the cost of keeping a persistent session alive across reruns.
"""

from __future__ import annotations

import asyncio
import base64
import sys

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client
from mcp.types import CallToolResult

from utils.logging_config import get_logger

logger = get_logger(__name__)

_SERVER_PARAMS = StdioServerParameters(
    command=sys.executable,
    args=["-m", "mcp_server.filesystem_server"],
)


class McpToolError(RuntimeError):
    """Raised when an MCP tool call returns an error result."""


def _extract_text(result: CallToolResult) -> str:
    texts = [block.text for block in result.content if getattr(block, "type", None) == "text"]
    return "\n".join(texts)


async def _call_tools(calls: list[tuple[str, dict]]) -> list[CallToolResult]:
    """Run multiple tool calls over a single subprocess/session.

    Each server subprocess spawn has real startup cost, so batching calls
    that are needed together (e.g. listing two directories) through one
    session is meaningfully cheaper than one spawn per call.
    """
    # Collected instead of raised immediately: raising McpToolError while
    # still inside these nested `async with` blocks lets anyio's
    # structured-concurrency task groups catch it during their own
    # __aexit__ cleanup and re-wrap it in an ExceptionGroup, which defeats
    # `except McpToolError` at the call site. Raising only after a clean
    # exit keeps the error type callers actually catch.
    results: list[CallToolResult] = []
    error_message: str | None = None
    async with stdio_client(_SERVER_PARAMS) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            for tool_name, arguments in calls:
                result = await session.call_tool(tool_name, arguments)
                if result.isError:
                    error_message = f"MCP tool '{tool_name}' failed: {_extract_text(result)}"
                    break
                results.append(result)

    if error_message is not None:
        raise McpToolError(error_message)
    return results


async def _call_tool(tool_name: str, arguments: dict) -> CallToolResult:
    results = await _call_tools([(tool_name, arguments)])
    return results[0]


def save_uploaded_report(filename: str, content: bytes) -> str:
    """Save an uploaded report's bytes via the MCP server. Returns the saved path."""
    encoded = base64.b64encode(content).decode("ascii")
    result = asyncio.run(_call_tool("save_upload", {"filename": filename, "content_base64": encoded}))
    structured = result.structuredContent or {}
    logger.info("Saved upload '%s' via MCP server", filename)
    return structured.get("path", filename)


def save_generated_report(filename: str, markdown_content: str) -> str:
    """Save a generated Markdown report via the MCP server. Returns the saved path."""
    result = asyncio.run(_call_tool("save_output_report", {"filename": filename, "content": markdown_content}))
    structured = result.structuredContent or {}
    logger.info("Saved generated report '%s' via MCP server", filename)
    return structured.get("path", filename)


def read_report(filename: str, directory: str = "uploads") -> str:
    """Read a report's text content from a workspace directory via the MCP server.

    Args:
        filename: Bare filename to read.
        directory: One of "uploads", "output", or "sample_reports".
    """
    result = asyncio.run(_call_tool("read_report", {"filename": filename, "directory": directory}))
    return _extract_text(result)


def list_reports(directory: str = "uploads") -> list[str]:
    """List filenames stored in a workspace directory via the MCP server.

    Args:
        directory: One of "uploads", "output", or "sample_reports".
    """
    result = asyncio.run(_call_tool("list_reports", {"directory": directory}))
    structured = result.structuredContent or {}
    return list(structured.get("filenames", []))


def list_reports_multi(directories: list[str]) -> dict[str, list[str]]:
    """List filenames across multiple workspace directories in one server session.

    Prefer this over calling list_reports() once per directory when you
    need more than one listing at a time - it spawns a single subprocess
    instead of one per directory.
    """
    results = asyncio.run(_call_tools([("list_reports", {"directory": d}) for d in directories]))
    output: dict[str, list[str]] = {}
    for directory, result in zip(directories, results):
        structured = result.structuredContent or {}
        output[directory] = list(structured.get("filenames", []))
    return output


def read_uploaded_report(filename: str) -> str:
    """Read back a previously uploaded report's text content via the MCP server."""
    return read_report(filename, directory="uploads")


def list_uploaded_reports() -> list[str]:
    """List filenames currently stored in the uploads workspace directory."""
    return list_reports(directory="uploads")
