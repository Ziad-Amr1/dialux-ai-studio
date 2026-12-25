"""Runnable stdio MCP server for DIALux AI Studio.

Only callable, non-planned, non-file-writing handlers are exposed. Planned native writes and
file-writing tools remain visible in the capability registry but are not MCP-callable yet.
"""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid
from typing import Any

from .handlers import dispatch
from .tool_schemas import build_tool_specs


def create_server():
    """Create the MCP server lazily so importing this module does not require the SDK."""
    try:
        from mcp.server import Server
        from mcp.types import TextContent, Tool
    except ImportError as exc:  # pragma: no cover - installation smoke test
        raise RuntimeError(
            'MCP SDK is missing. Install it with: python -m pip install "mcp>=1.0.0"'
        ) from exc

    server = Server("dialux-ai-studio")

    @server.list_tools()
    async def list_mcp_tools() -> list[Tool]:
        return [
            Tool(
                name=spec["name"],
                description=spec["description"],
                inputSchema=spec["inputSchema"],
            )
            for spec in build_tool_specs()
        ]

    @server.call_tool()
    async def call_mcp_tool(name: str, arguments: dict[str, Any] | None) -> list[TextContent]:
        result = dispatch(name, arguments or {}, request_id=f"mcp-{uuid.uuid4().hex}")
        return [
            TextContent(
                type="text",
                text=json.dumps(result, ensure_ascii=False, separators=(",", ":")),
            )
        ]

    return server


async def _run_stdio() -> None:
    try:
        from mcp.server.stdio import stdio_server
    except ImportError as exc:  # pragma: no cover - installation smoke test
        raise RuntimeError(
            'MCP SDK is missing. Install it with: python -m pip install "mcp>=1.0.0"'
        ) from exc

    server = create_server()
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            server.create_initialization_options(),
        )


def main() -> None:
    logging.basicConfig(stream=sys.stderr, level=logging.INFO)
    try:
        asyncio.run(_run_stdio())
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
