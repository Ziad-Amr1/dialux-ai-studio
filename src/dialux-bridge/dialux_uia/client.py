"""Thin, allow-listed wrapper around ``scripts/dialux_ui.ps1``.

This bridge talks to DIALux only through the product's normal UI Automation surface. It
must execute inside the user's interactive desktop session; from an isolated agent
desktop the DIALux window is invisible and every action reports ``NOT_RUNNING``/no window.

All actions are allow-listed here and in the PowerShell driver. ``open_copy`` always
copies the selected source into the configured workspace and starts only that copy. No
arbitrary PowerShell is ever constructed: arguments are passed as a fixed argument vector,
never interpolated into a command string.
"""

from __future__ import annotations

import json
import shutil
import subprocess  # noqa: S404 - fixed argv, no shell
import sys
from pathlib import Path

ALLOWED_ACTIONS = frozenset(
    {
        "status", "version", "modes", "dump", "select-mode", "select-tool",
        "open-copy", "import-luminaire", "calculate", "invoke-tool-action",
        "inspect-project-tree", "inspect-import-menu", "inspect-active-luminaire",
        "inspect-report-save-menu",
    }
)
DIALUX_TOOL_IDS = frozenset(
    {
        "IfcTool",
        "SpaceTool",
        "RoomElementTool",
        "MaterialTool",
        "LuminaireArrangementTool",
        "LampTool",
        "LightSceneTool",
        "DwgExportTool",
        "IfcExportTool",
        "DrawingTool",
        "SiteTool",
        "StoreyTool",
        "BuildingOpeningTool",
        "FacadeElementTool",
        "RoofTool",
        "CeilingTool",
        "OpeningTool",
        "FurnitureTool",
        "JointTool",
        "FilterTool",
        "MaintenanceFactorTool",
        "EnergyPerformanceTool",
        "EmergencyLightingLuminaireArrangementTool",
        "LinesAndTextTool",
        "MultiSelectionTool",
        "ViewTool",
        "ProjectTreeTool",
        "OutputTreeTool",
        "OutputLayoutTool",
        "RaytraceTool",
        "WorkplaneTool",
        "TaskAreaTool",
        "ActivityAreaTool",
        "RoomMainSurfacesTool",
        "EmergencyLightingAreasTool",
        "ObtrusiveLightTool",
    }
)
DIALUX_TOOL_ACTIONS = {
    "LuminaireArrangementTool": frozenset(
        {
            "aid_DrawRectangle",
            "aid_DrawPolygon",
            "aid_DrawCircle",
            "aid_DrawLine",
            "aid_DrawPoint",
        }
    ),
    "SpaceTool": frozenset(
        {
            "aid_AddRectangleContour",
            "aid_AddCircleContour",
            "aid_AddPolygonContour",
        }
    ),
    "OutputTreeTool": frozenset({"aid_RenderProjectDocument"}),
}

LUMINAIRE_FILE_SUFFIXES = frozenset({".ies", ".ldt", ".gldf", ".uld", ".cib", ".ltl"})
DIALUX_MODES = (
    "ProjectInfoMode",
    "BuildingConstructionMode",
    "LightingDesignMode",
    "ResultMode",
    "ExportMode",
    "OutputMode",
)
_LIVE_PROJECT_MARKERS = ("\\dialux\\projects\\", "/dialux/projects/")


class UiaError(RuntimeError):
    """The UI Automation bridge could not run or returned an unusable result."""


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def script_path() -> Path:
    return _repo_root() / "scripts" / "dialux_ui.ps1"


def _powershell_executable() -> str:
    for candidate in ("pwsh", "powershell"):
        found = shutil.which(candidate)
        if found:
            return found
    raise UiaError("no PowerShell executable found (pwsh or powershell)")


def _is_live_project(path: Path) -> bool:
    return any(marker in path.as_posix().lower() for marker in _LIVE_PROJECT_MARKERS)


def run_action(
    action: str,
    *,
    mode: str | None = None,
    tool_id: str | None = None,
    tool_action_id: str | None = None,
    evo: str | Path | None = None,
    file_path: str | Path | None = None,
    process_id: int | None = None,
    work_dir: str | Path | None = None,
    allow_original: bool = False,
    depth: int = 6,
    max_nodes: int = 1500,
    timeout_s: float = 120.0,
    wait_seconds: int = 30,
) -> dict:
    """Run one allow-listed action and return its JSON result (never raises on ok=false)."""
    if allow_original:
        raise UiaError("allow_original is permanently disabled; use a disposable working copy")
    if sys.platform != "win32":
        raise UiaError("UI Automation is only available on Windows")
    if action not in ALLOWED_ACTIONS:
        raise UiaError(f"action not allowed: {action}")
    if action == "select-mode" and mode not in DIALUX_MODES:
        raise UiaError(f"mode not allowed: {mode}")
    if action == "select-tool" and tool_id not in DIALUX_TOOL_IDS:
        raise UiaError(f"tool id not allow-listed: {tool_id}")
    if action == "invoke-tool-action":
        if tool_id not in DIALUX_TOOL_ACTIONS:
            raise UiaError(f"tool does not expose approved actions: {tool_id}")
        if tool_action_id not in DIALUX_TOOL_ACTIONS[tool_id]:
            raise UiaError(
                f"action {tool_action_id!r} is not allow-listed for tool {tool_id!r}"
            )
    if action in {"calculate", "invoke-tool-action"} and (
        isinstance(wait_seconds, bool) or not isinstance(wait_seconds, int)
        or not 1 <= wait_seconds <= 600
    ):
        raise UiaError("wait_seconds must be an integer between 1 and 600")
    if action == "import-luminaire":
        if file_path is None:
            raise UiaError("import-luminaire requires file_path")
        candidate = Path(file_path).expanduser().resolve()
        if not candidate.is_file() or candidate.suffix.lower() not in LUMINAIRE_FILE_SUFFIXES:
            raise UiaError(f"unsupported or missing luminaire file: {candidate}")
    if process_id is not None and process_id < 1:
        raise UiaError("process_id must be a positive PID")

    argv = [
        _powershell_executable(),
        "-NoProfile",
        "-NonInteractive",
        "-File",
        str(script_path()),
        "-Action",
        action,
        "-MaxDepth",
        str(depth),
        "-MaxNodes",
        str(max_nodes),
    ]
    if mode:
        argv += ["-Mode", mode]
    if action in {"select-tool", "invoke-tool-action"} and tool_id is not None:
        argv += ["-ToolId", tool_id]
    if action == "invoke-tool-action" and tool_action_id is not None:
        argv += ["-ToolActionId", tool_action_id]
    if action in {"calculate", "invoke-tool-action"}:
        argv += ["-WaitSeconds", str(wait_seconds)]
    if action == "import-luminaire" and file_path is not None:
        argv += ["-FilePath", str(Path(file_path).expanduser().resolve())]
    if process_id is not None:
        argv += ["-ProcessId", str(process_id)]
    if evo is not None:
        source = Path(evo).expanduser().resolve()
        if not source.is_file():
            raise UiaError(f"not a file: {source}")
        # The PowerShell action copies this source to the confined workspace and opens
        # only the copy; the original path is never passed to Start-Process.
        argv += ["-Evo", str(source)]
    if work_dir is not None:
        argv += ["-WorkDir", str(Path(work_dir).expanduser().resolve())]
    try:
        completed = subprocess.run(  # noqa: S603 - fixed argv
            argv,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise UiaError(f"UI action timed out after {timeout_s}s: {action}") from exc

    stdout = (completed.stdout or "").strip()
    if not stdout:
        raise UiaError(f"no output from UI action {action}: {completed.stderr or ''}".strip())
    try:
        return json.loads(stdout.splitlines()[-1])
    except json.JSONDecodeError as exc:
        raise UiaError(f"unreadable UI action result for {action}: {stdout[:200]}") from exc


def status(**kwargs) -> dict:
    return run_action("status", **kwargs)


def list_modes(**kwargs) -> dict:
    return run_action("modes", **kwargs)


def select_mode(mode: str, **kwargs) -> dict:
    return run_action("select-mode", mode=mode, **kwargs)


def select_tool(tool_id: str, **kwargs) -> dict:
    """Select one captured, allow-listed tool tab without editing project data."""
    return run_action("select-tool", tool_id=tool_id, **kwargs)


def invoke_tool_action(tool_id: str, tool_action_id: str, **kwargs) -> dict:
    """Arm one owner-captured DIALux tool command; viewport placement is not performed."""
    return run_action(
        "invoke-tool-action",
        tool_id=tool_id,
        tool_action_id=tool_action_id,
        **kwargs,
    )


def dump(**kwargs) -> dict:
    return run_action("dump", **kwargs)


def open_copy(evo: str | Path, **kwargs) -> dict:
    return run_action("open-copy", evo=evo, **kwargs)


def version(**kwargs) -> dict:
    """Read the running DIALux executable file version without changing the UI."""
    return run_action("version", **kwargs)


def calculate(*, wait_seconds: int = 30, **kwargs) -> dict:
    """Invoke calculation and observe the button lifecycle on a disposable working copy."""
    return run_action("calculate", wait_seconds=wait_seconds, **kwargs)


def import_luminaire_file(file_path: str | Path, **kwargs) -> dict:
    """Submit a supported local photometry file through DIALux File > Import."""
    return run_action("import-luminaire", file_path=file_path, **kwargs)


def inspect_project_tree(**kwargs) -> dict:
    """Read currently visible DIALux Project Tree items; does not expand or edit the model."""
    return run_action("inspect-project-tree", **kwargs)


def inspect_import_menu(**kwargs) -> dict:
    """Expand File > Import and list visible import options without selecting one."""
    return run_action("inspect-import-menu", **kwargs)


def inspect_active_luminaire(**kwargs) -> dict:
    """Read the active LuminaireArrangementTool product metadata and technical fields."""
    return run_action("inspect-active-luminaire", **kwargs)


def inspect_report_save_menu(**kwargs) -> dict:
    """Expand the native report Save as menu and list visible formats without saving."""
    return run_action("inspect-report-save-menu", **kwargs)
