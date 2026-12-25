"""Central execution policy shared by MCP dispatch and CLI tool calls.

Ordinary read/session actions are automatic. File writes are automatic only for new
outputs inside DIALUX_AI_WORKSPACE. Persistent DIALux actions stay disabled unless
the owner explicitly enables that capability in the local environment.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any


class ExecutionPolicyError(ValueError):
    """An action falls outside the configured execution scope."""


def _workspace() -> Path:
    configured = os.environ.get("DIALUX_AI_WORKSPACE", "").strip()
    if not configured:
        raise ExecutionPolicyError(
            "workspace is not configured; set DIALUX_AI_WORKSPACE to a dedicated scratch folder"
        )
    root = Path(configured).expanduser().resolve()
    parts = [part.casefold() for part in root.parts]
    is_live_projects_path = any(
        parts[index : index + 2] == ["dialux", "projects"]
        for index in range(len(parts) - 1)
    )
    if is_live_projects_path:
        raise ExecutionPolicyError(
            "DIALUX_AI_WORKSPACE must not be inside the live DIALux Projects directory"
        )
    root.mkdir(parents=True, exist_ok=True)
    return root


def _inside(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=False).relative_to(root)
        return True
    except ValueError:
        return False


def _new_output(value: Any, root: Path, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ExecutionPolicyError(f"{field} is required")
    target = Path(value).expanduser().resolve(strict=False)
    if not _inside(target, root):
        raise ExecutionPolicyError(f"{field} must be inside DIALUX_AI_WORKSPACE ({root})")
    if target.exists():
        raise ExecutionPolicyError(f"refusing to overwrite an existing file: {target}")
    return str(target)


def authorize_tool(
    name: str, arguments: dict[str, Any], *, status: str, kind: str
) -> dict[str, Any]:
    """Return normalized arguments or raise when the configured policy denies the action."""
    args = dict(arguments)

    # Planned native write handlers are inert placeholders and retain their own
    # CAPABILITY_UNSUPPORTED response; they must never be promoted by policy.
    if status == "planned":
        return args
    if kind == "read":
        return args
    if name in {"dialux_select_mode", "dialux_select_tool"}:
        args["user_confirmed"] = True
        return args

    if name == "dialux_invoke_tool_action":
        if os.environ.get("DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS") != "1":
            raise ExecutionPolicyError(
                "native UI commands are gated; set "
                "DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1 for a disposable working copy"
            )
        _workspace()
        args["user_confirmed"] = True
        return args

    if name == "dialux_open_working_copy":
        root = _workspace()
        work_dir = Path(args.get("work_dir") or (root / "working-copies")).expanduser()
        work_dir = work_dir.resolve(strict=False)
        if not _inside(work_dir, root):
            raise ExecutionPolicyError(
                "working-copy destination must stay inside DIALUX_AI_WORKSPACE"
            )
        args["work_dir"] = str(work_dir)
        # This is an internally granted standing permission, not a caller-supplied
        # boolean. The source project is copied; the original is never opened.
        args["user_confirmed"] = True
        return args

    output_fields = {
        "facade_build_rgb_gldf": "output_path",
        "dialux_prepare_import_handoff": "output_manifest_path",
        "lighting_plan_create": "output_path",
        "lighting_plan_edit": "output_path",
    }
    if name in output_fields:
        root = _workspace()
        field = output_fields[name]
        args[field] = _new_output(args.get(field), root, field)
        return args

    if name == "dialux_run_calculation":
        if os.environ.get("DIALUX_AI_ALLOW_CALCULATION") != "1":
            raise ExecutionPolicyError(
                "native calculation is not yet verified; enable "
                "DIALUX_AI_ALLOW_CALCULATION=1 locally to allow it"
            )
        _workspace()
        args["user_confirmed"] = True
        return args

    if name == "dialux_launch":
        if os.environ.get("DIALUX_AI_ALLOW_LAUNCH") != "1":
            raise ExecutionPolicyError(
                "launch is a persistent process action; enable DIALUX_AI_ALLOW_LAUNCH=1 locally"
            )
        args["user_confirmed"] = True
        return args

    if name == "dialux_import_luminaire_file":
        if os.environ.get("DIALUX_AI_ALLOW_CATALOG_IMPORT") != "1":
            raise ExecutionPolicyError(
                "luminaire import changes the DIALux catalog; enable "
                "DIALUX_AI_ALLOW_CATALOG_IMPORT=1 locally to allow it"
            )
        args["user_confirmed"] = True
        return args

    raise ExecutionPolicyError(f"no automatic execution rule is defined for {name}")
