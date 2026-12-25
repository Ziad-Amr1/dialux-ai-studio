"""Launch the installed DIALux AI Studio stdio MCP server.

Install the checkout first with: python -m pip install -e .
"""
from importlib import import_module

main = import_module("dialux_mcp.server").main


if __name__ == "__main__":
    main()
