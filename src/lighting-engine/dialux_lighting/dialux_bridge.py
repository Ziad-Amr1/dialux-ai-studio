"""Supported file-exchange handoff for DIALux evo.

This module prepares IFC + GLDF inputs and can launch an explicitly supplied DIALux
executable after confirmation. It does not automate luminaire placement, calculation,
rendering, or report export; those require a verified, version-specific local workflow.
"""
from __future__ import annotations

import json
import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .gldf import GldfError, validate_gldf_package


class DialuxBridgeError(ValueError):
    """Invalid import package or unsupported local execution request."""


def prepare_dialux_import_handoff(
    *,
    ifc_path: str,
    gldf_paths: tuple[str, ...] = (),
    output_manifest_path: str,
) -> dict[str, Any]:
    """Validate supported input files and write a manual DIALux import manifest."""
    ifc = Path(ifc_path).expanduser().resolve()
    if not ifc.is_file() or ifc.suffix.lower() != ".ifc":
        raise DialuxBridgeError(f"ifc_path must be an existing IFC file: {ifc}")
    with ifc.open("rb") as stream:
        header = stream.read(64)
    if b"ISO-10303-21" not in header:
        raise DialuxBridgeError("IFC file is missing the ISO-10303-21 STEP header")

    gldf_reports = []
    for item in gldf_paths:
        try:
            gldf_reports.append(validate_gldf_package(item))
        except GldfError as exc:
            raise DialuxBridgeError(str(exc)) from exc

    manifest = {
        "created_at": datetime.now(UTC).isoformat(),
        "status": "ready_for_manual_dialux_import",
        "execution_mode": "supported_file_exchange_with_human_handoff",
        "ifc_model": str(ifc),
        "gldf_packages": gldf_reports,
        "steps": [
            "Open DIALux evo 14 or later.",
            "Import the IFC model using the supported IFC import workflow (DIALux Pro required).",
            "Import the supplied GLDF luminaire packages into the luminaire workflow (GLDF requires DIALux evo 12 or later).",
            "Place the luminaires in the model and assign the intended variants and mounting positions.",
            "Set aiming, light scenes, calculation objects and project-specific calculation settings.",
            "Run the calculation inside DIALux evo and inspect the native result visualisations.",
            "Export the DIALux report and the lighting model as IFC for independent read-back.",
            "Return the exported report and IFC to the agent for verification.",
        ],
        "not_automated": [
            "IFC import into the running DIALux process",
            "Luminaire placement and aiming",
            "Starting a DIALux calculation",
            "Rendering and report export",
            "Native result read-back",
        ],
        "verification": {
            "ifc_header": "valid",
            "gldf_container_checks": "performed",
            "gldf_xsd_validation": "not_performed",
            "dialux_import_test": "not_performed",
            "native_calculation_test": "not_performed",
        },
    }
    output = Path(output_manifest_path).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    manifest["manifest_path"] = str(output)
    return manifest


def launch_dialux(
    *,
    executable_path: str,
    user_confirmed: bool,
) -> dict[str, Any]:
    """Launch DIALux evo only after explicit confirmation; does not run calculations."""
    if not user_confirmed:
        raise DialuxBridgeError("user_confirmed=true is required before launching DIALux")
    if os.name != "nt":
        raise DialuxBridgeError("DIALux evo launch is supported only on Windows")
    executable = Path(executable_path).expanduser().resolve()
    if not executable.is_file() or executable.suffix.lower() != ".exe":
        raise DialuxBridgeError(f"executable_path must be an existing Windows .exe: {executable}")
    process = subprocess.Popen([str(executable)], close_fds=True)
    return {
        "status": "launched",
        "pid": process.pid,
        "executable": str(executable),
        "native_calculation_started": False,
        "next_step": "Complete the documented IFC/GLDF import and run the calculation in DIALux evo.",
    }
