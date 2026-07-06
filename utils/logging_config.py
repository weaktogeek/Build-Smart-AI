"""Centralized logging configuration for BuildSmart AI.

Every entry point (Streamlit app, MCP server, CLI scripts, tests) should
call :func:`setup_logging` once at startup instead of configuring the
``logging`` module ad hoc.
"""

from __future__ import annotations

import logging
import sys

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_configured = False


def setup_logging(level: str = "INFO", stream=sys.stdout) -> None:
    """Configure the root logger exactly once per process.

    Subsequent calls only adjust the log level, so importing this module
    from multiple entry points (e.g. Streamlit re-running the script) is
    always safe and idempotent.

    Args:
        level: Root log level, e.g. "INFO".
        stream: Where log records are written. Defaults to stdout, but
            MCP stdio servers (see mcp_server/filesystem_server.py) must
            pass sys.stderr - stdout is reserved for the MCP JSON-RPC
            protocol stream, and any stray log line written there would
            corrupt it.
    """
    global _configured

    root_logger = logging.getLogger()
    root_logger.setLevel(level.upper())

    if _configured:
        return

    handler = logging.StreamHandler(stream=stream)
    handler.setFormatter(logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT))
    root_logger.addHandler(handler)

    _configured = True


def get_logger(name: str) -> logging.Logger:
    """Convenience wrapper around :func:`logging.getLogger`."""
    return logging.getLogger(name)
