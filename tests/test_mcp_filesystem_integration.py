"""End-to-end MCP protocol test: a real client talking to a real server
subprocess over stdio - no mocking of the MCP SDK at all.

This spawns ``python -m mcp_server.filesystem_server`` as an actual child
process (pointed at a temporary workspace via environment variables) and
drives it with a real ``mcp.ClientSession``, proving the stdio transport,
tool registration, and structured-output wiring genuinely work - not just
that the tool functions work when called directly in-process (see
test_filesystem_server_tools.py for that).
"""

from __future__ import annotations

import asyncio
import base64
import os
import sys

import pytest
from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client

pytestmark = pytest.mark.integration


def _server_params(tmp_path) -> StdioServerParameters:
    return StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.filesystem_server"],
        env={
            **os.environ,
            "BUILDSMART_UPLOADS_DIR": str(tmp_path / "uploads"),
            "BUILDSMART_OUTPUT_DIR": str(tmp_path / "output"),
            "BUILDSMART_SAMPLE_REPORTS_DIR": str(tmp_path / "sample_reports"),
        },
    )


def test_full_mcp_round_trip_through_real_subprocess(tmp_path) -> None:
    asyncio.run(_run_round_trip(tmp_path))


async def _run_round_trip(tmp_path) -> None:
    async with stdio_client(_server_params(tmp_path)) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            init_result = await session.initialize()
            assert init_result.serverInfo.name == "buildsmart-filesystem"

            tools = await session.list_tools()
            tool_names = {tool.name for tool in tools.tools}
            assert {"list_reports", "read_report", "save_upload", "save_output_report"} <= tool_names

            content = b"Daily report: crane inspection overdue."
            save_result = await session.call_tool(
                "save_upload",
                {"filename": "site4.txt", "content_base64": base64.b64encode(content).decode("ascii")},
            )
            assert not save_result.isError
            assert save_result.structuredContent["bytes_written"] == len(content)

            read_result = await session.call_tool(
                "read_report", {"filename": "site4.txt", "directory": "uploads"}
            )
            assert not read_result.isError
            read_text = "".join(block.text for block in read_result.content if hasattr(block, "text"))
            assert read_text == content.decode("utf-8")

            list_result = await session.call_tool("list_reports", {"directory": "uploads"})
            assert list_result.structuredContent["filenames"] == ["site4.txt"]

            traversal_result = await session.call_tool(
                "read_report", {"filename": "../../etc/passwd", "directory": "uploads"}
            )
            assert traversal_result.isError
