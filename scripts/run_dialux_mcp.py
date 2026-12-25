"""Launch the DIALux AI Studio stdio MCP server from a source checkout."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for relative in (
    "src/agent-runtime",
    "src/project-engine",
    "src/dialux-bridge",
    "src/geometry-engine",
    "src/reporting",
    "src/lighting-engine",
    "src/mcp-server",
):
    sys.path.insert(0, str(ROOT / relative))

from dialux_mcp.server import main  # noqa: E402

if __name__ == "__main__":
    main()
