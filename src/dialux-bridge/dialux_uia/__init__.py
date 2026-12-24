"""Allow-listed UI Automation bridge to a running DIALux evo (run in a user session)."""

from .client import (
    DIALUX_MODES,
    UiaError,
    dump,
    list_modes,
    open_copy,
    run_action,
    select_mode,
    status,
    version,
)

__all__ = [
    "DIALUX_MODES",
    "UiaError",
    "dump",
    "list_modes",
    "open_copy",
    "run_action",
    "select_mode",
    "status",
    "version",
]
