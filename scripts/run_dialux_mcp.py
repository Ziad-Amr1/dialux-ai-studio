"""Launch the installed DIALux AI Studio stdio MCP server.

Install the checkout first with: python -m pip install -e .
"""
from __future__ import annotations

from dialux_mcp.server import main  # noqa: I001


if __name__ == "__main__":
    main()
