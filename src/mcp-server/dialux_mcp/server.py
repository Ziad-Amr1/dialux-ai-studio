"""Runnable stdio MCP server for DIALux AI Studio (MCP Python SDK v2)."""
from __future__ import annotations

import asyncio
import json
import logging
import sys
import uuid
from typing import Any

from jsonschema import ValidationError, validate

from .handlers import dispatch
from .tool_schemas import TOOL_SCHEMAS, build_tool_specs


def create_server():
    """Create a low-level MCP v2 server with explicit request/result types."""
    try:
        from mcp.server import Server, ServerRequestContext
        from mcp.types import (
            CallToolRequestParams,
            CallToolResult,
            ListToolsResult,
            PaginatedRequestParams,
            TextContent,
            Tool,
        )
    except ImportError as exc:  # pragma: no cover - installation smoke test
        raise RuntimeError(
            'MCP SDK v2 is missing. Install it with: python -m pip install "mcp>=2,<3"'
        ) from exc

    async def list_mcp_tools(
        ctx: ServerRequestContext,
        params: PaginatedRequestParams | None,
    ) -> ListToolsResult:
        del ctx, params
        tools = [
            Tool(
                name=spec["name"],
                description=spec["description"],
                input_schema=spec["inputSchema"],
            )
            for spec in build_tool_specs()
        ]
        return ListToolsResult(tools=tools)

    async def call_mcp_tool(
        ctx: ServerRequestContext,
        params: CallToolRequestParams,
    ) -> CallToolResult:
        del ctx
        name = params.name
        arguments: dict[str, Any] = params.arguments or {}
        request_id = f"mcp-{uuid.uuid4().hex}"

        schema = TOOL_SCHEMAS.get(name)
        if schema is None:
            result = {
                "ok": False,
                "error": {"code": "UNKNOWN_TOOL", "message": f"tool not exposed: {name}"},
                "request_id": request_id,
                "tool": name,
            }
        else:
            try:
                validate(instance=arguments, schema=schema)
            except ValidationError as exc:
                result = {
                    "ok": False,
                    "error": {
                        "code": "INVALID_ARGUMENTS",
                        "message": exc.message,
                        "path": list(exc.absolute_path),
                    },
                    "request_id": request_id,
                    "tool": name,
                }
            else:
                result = dispatch(name, arguments, request_id=request_id)

        return CallToolResult(
            content=[
                TextContent(
                    type="text",
                    text=json.dumps(result, ensure_ascii=False, separators=(",", ":")),
                )
            ],
            is_error=not result.get("ok", False),
        )

    return Server(
        "dialux-ai-studio",
        on_list_tools=list_mcp_tools,
        on_call_tool=call_mcp_tool,
    )


async def _run_stdio() -> None:
    try:
        from mcp.server.stdio import stdio_server
    except ImportError as exc:  # pragma: no cover - installation smoke test
        raise RuntimeError(
            'MCP SDK v2 is missing. Install it with: python -m pip install "mcp>=2,<3"'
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
