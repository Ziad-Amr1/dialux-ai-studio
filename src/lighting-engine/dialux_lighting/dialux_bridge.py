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
            (
                "Import the supplied GLDF luminaire packages into the luminaire workflow "
                "(GLDF requires DIALux evo 12 or later)."
            ),
            (
                "Place the luminaires in the model and assign the intended variants "
                "and mounting positions."
            ),
            (
                "Set aiming, light scenes, calculation objects and project-specific "
                "calculation settings."
            ),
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
    process = subprocess.Popen([str(executable)], close_fds=True)  # noqa: S603 - explicit .exe path, no shell
    return {
        "status": "launched",
        "pid": process.pid,
        "executable": str(executable),
        "native_calculation_started": False,
        "next_step": (
            "Complete the documented IFC/GLDF import and run the calculation in DIALux evo."
        ),
    }


def open_dialux_working_copy(
    *,
    project_path: str,
    work_dir: str | None = None,
    user_confirmed: bool,
) -> dict[str, Any]:
    """Open a verified working copy through the existing allow-listed Windows UIA bridge."""
    if not user_confirmed:
        raise DialuxBridgeError("user_confirmed=true is required before opening a project copy")
    try:
        from dialux_uia import UiaError, open_copy
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = open_copy(project_path, work_dir=work_dir)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux UIA could not open the working copy"))
        )
    return {
        "status": "working_copy_opened",
        "copy": result.get("copy"),
        "native_calculation_started": False,
        "next_step": (
            "Import the IFC model and GLDF luminaires, place and aim fixtures, "
            "then run the calculation manually in DIALux evo."
        ),
    }


def select_dialux_mode(*, mode: str, user_confirmed: bool) -> dict[str, Any]:
    """Select an allow-listed DIALux mode; does not trigger calculation or save."""
    if not user_confirmed:
        raise DialuxBridgeError("user_confirmed=true is required before changing DIALux view")
    try:
        from dialux_uia import DIALUX_MODES, UiaError, select_mode
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    if mode not in DIALUX_MODES:
        raise DialuxBridgeError(f"mode is not allow-listed: {mode}")
    try:
        result = select_mode(mode)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux UIA could not select the requested mode"))
        )
    return {"status": "mode_selected", "mode": mode, "calculation_started": False}


def inspect_dialux_ui() -> dict[str, Any]:
    """Read-only UI/process status from the current interactive Windows session."""
    try:
        from dialux_uia import UiaError, status
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        return status()
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc


def inspect_dialux_report_save_menu(*, process_id: int | None = None) -> dict[str, Any]:
    """Expand the native report Save as menu and list available formats without saving."""
    try:
        from dialux_uia import UiaError, inspect_report_save_menu
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = inspect_report_save_menu(process_id=process_id)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux report Save as menu inspection failed"))
        )
    return {
        "status": "report_save_menu_inspected",
        **result.get("report_save_menu", {}),
        "provenance": "native-dialux-ui-automation",
        "project_modified": False,
    }


def inspect_dialux_active_luminaire(*, process_id: int | None = None) -> dict[str, Any]:
    """Read the active LuminaireArrangementTool product and photometry panel."""
    try:
        from dialux_uia import UiaError, inspect_active_luminaire
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = inspect_active_luminaire(process_id=process_id)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux active luminaire inspection failed"))
        )
    return {
        "status": "active_luminaire_inspected",
        **result.get("active_luminaire", {}),
        "provenance": "native-dialux-ui-automation",
        "project_modified": False,
    }


def inspect_dialux_import_menu(*, process_id: int | None = None) -> dict[str, Any]:
    """Expand and read File > Import options without selecting an import command."""
    try:
        from dialux_uia import UiaError, inspect_import_menu
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = inspect_import_menu(process_id=process_id)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux File > Import menu inspection failed"))
        )
    return {
        "status": "import_menu_inspected",
        **result.get("import_menu", {}),
        "provenance": "native-dialux-ui-automation",
        "project_modified": False,
    }


def inspect_dialux_project_tree(*, process_id: int | None = None) -> dict[str, Any]:
    """Read visible native Project Tree nodes without expanding or editing the model."""
    try:
        from dialux_uia import UiaError, inspect_project_tree
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = inspect_project_tree(process_id=process_id)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux Project Tree inspection failed"))
        )
    return {
        "status": "project_tree_inspected",
        **result.get("project_tree", {}),
        "provenance": "native-dialux-ui-automation",
        "project_modified": False,
    }


def inspect_dialux_version() -> dict[str, Any]:
    """Read the running DIALux file version and keep native writes disabled."""
    try:
        from dialux_uia import UiaError, version
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = version()
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux version probe did not complete"))
        )
    return {
        "status": "version_detected",
        "file_version": result.get("file_version"),
        "product_version": result.get("product_version"),
        "executable": result.get("executable"),
        "expected_version": result.get("expected_version", "5.14.1.2"),
        "exact_build_match": bool(result.get("exact_build_match")),
        "ui_map_verified": False,
        "native_write_enabled": False,
        "calculation_enabled": False,
        "note": result.get("note"),
    }


def select_dialux_tool(
    *, tool_id: str, user_confirmed: bool, process_id: int | None = None
) -> dict[str, Any]:
    """Select one captured, allow-listed tool tab; does not edit project data."""
    if not user_confirmed:
        raise DialuxBridgeError("user_confirmed=true is required before changing the active tool")
    try:
        from dialux_uia import DIALUX_TOOL_IDS, UiaError, select_tool
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    if tool_id not in DIALUX_TOOL_IDS:
        raise DialuxBridgeError(f"tool id is not allow-listed: {tool_id}")
    try:
        result = select_tool(tool_id, process_id=process_id)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(str(result.get("error", "DIALux tool selection failed")))
    return {
        "status": "tool_selected",
        **result.get("tool_selection", {}),
        "project_modified": False,
    }


def invoke_dialux_tool_action(
    *,
    tool_id: str,
    tool_action_id: str,
    user_confirmed: bool,
    process_id: int | None = None,
    wait_seconds: int = 30,
) -> dict[str, Any]:
    """Invoke one captured DIALux tool-panel command on a verified disposable copy.

    Drawing and placement commands only arm the corresponding DIALux interaction mode.
    The 3D viewport gesture and native object read-back are deliberately not synthesized.
    The OutputTree render action may report that the native preview is ready, but does not
    save or export a PDF.
    """
    if not user_confirmed:
        raise DialuxBridgeError(
            "user_confirmed=true is required before invoking a native DIALux UI command"
        )
    if (
        isinstance(wait_seconds, bool)
        or not isinstance(wait_seconds, int)
        or not 1 <= wait_seconds <= 600
    ):
        raise DialuxBridgeError("wait_seconds must be an integer between 1 and 600")
    try:
        from dialux_uia import DIALUX_TOOL_ACTIONS, UiaError, invoke_tool_action
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    if tool_id not in DIALUX_TOOL_ACTIONS:
        raise DialuxBridgeError(f"tool does not expose approved actions: {tool_id}")
    if tool_action_id not in DIALUX_TOOL_ACTIONS[tool_id]:
        raise DialuxBridgeError(
            f"action {tool_action_id!r} is not allow-listed for tool {tool_id!r}"
        )
    try:
        result = invoke_tool_action(
            tool_id,
            tool_action_id,
            process_id=process_id,
            wait_seconds=wait_seconds,
        )
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux tool action could not be invoked"))
        )
    action = result.get("tool_action", {})
    action["project_element_created"] = False
    action["project_write_verified"] = False
    action["native_project_change_verified"] = False
    return {
        "status": "native_tool_command_invoked",
        **action,
    }


def run_dialux_calculation(
    *,
    user_confirmed: bool,
    process_id: int | None = None,
    wait_seconds: int = 30,
) -> dict[str, Any]:
    """Invoke native calculation and observe button/label state; this does not verify results."""
    if not user_confirmed:
        raise DialuxBridgeError("user_confirmed=true is required before calculating")
    if (
        isinstance(wait_seconds, bool)
        or not isinstance(wait_seconds, int)
        or not 1 <= wait_seconds <= 600
    ):
        raise DialuxBridgeError(
            "wait_seconds must be an integer between 1 and 600"
        )
    try:
        from dialux_uia import UiaError, calculate
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = calculate(process_id=process_id, wait_seconds=wait_seconds)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(str(result.get("error", "DIALux calculation was not started")))
    calculation = result.get("calculation", {})
    calculation.setdefault("completion_verified", False)
    calculation.setdefault("native_result_readback_required", True)
    calculation["next_step"] = (
        "Verify native results in DIALux and export the native report. The observed "
        "CalculationCommandText/Calculate-button return-to-idle cycle is only a UI "
        "lifecycle signal, not proof of successful calculation."
    )
    return calculation


def dump_dialux_ui(*, depth: int = 5, max_nodes: int = 1000) -> dict[str, Any]:
    """Read a bounded UIA control tree to discover version-specific control identifiers."""
    if not 1 <= depth <= 10:
        raise DialuxBridgeError("depth must be between 1 and 10")
    if not 1 <= max_nodes <= 5000:
        raise DialuxBridgeError("max_nodes must be between 1 and 5000")
    try:
        from dialux_uia import UiaError, dump
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = dump(depth=depth, max_nodes=max_nodes)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux UIA could not inspect the current window"))
        )
    return result



def import_luminaire_file(
    *,
    file_path: str,
    user_confirmed: bool,
    process_id: int | None = None,
) -> dict[str, Any]:
    """Submit a local photometry file through the native File > Import dialog.

    Dialog closure confirms only that the file selection was submitted; it does not prove
    that DIALux parsed the file, added it to the catalog, or placed a fixture.
    """
    if not user_confirmed:
        raise DialuxBridgeError(
            "user_confirmed=true is required before importing a luminaire file"
        )
    source = Path(file_path).expanduser().resolve()
    allowed = {".ies", ".ldt", ".gldf", ".uld", ".cib", ".ltl"}
    if not source.is_file() or source.suffix.lower() not in allowed:
        raise DialuxBridgeError(
            f"file_path must be an existing supported photometry file: {source}"
        )
    try:
        from dialux_uia import UiaError
        from dialux_uia import import_luminaire_file as uia_import
    except ImportError as exc:
        raise DialuxBridgeError("dialux_uia bridge is not available in this runtime") from exc
    try:
        result = uia_import(source, process_id=process_id)
    except UiaError as exc:
        raise DialuxBridgeError(str(exc)) from exc
    if not result.get("ok"):
        raise DialuxBridgeError(
            str(result.get("error", "DIALux luminaire import was not submitted"))
        )
    return {
        "status": "file_selection_submitted",
        "file_name": source.name,
        "process_id": process_id,
        "dialog_closed": bool(result.get("import", {}).get("dialog_closed")),
        "verification": "file_dialog_closed_only",
        "native_calculation_started": False,
        "fixture_placed": False,
        "next_step": "Verify the luminaire is available in the DIALux catalog before placement.",
    }
