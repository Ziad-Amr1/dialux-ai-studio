"""Execution policy tests: scoped automatic writes and denied persistent actions."""
from __future__ import annotations

import pytest

from dialux_mcp.execution_policy import ExecutionPolicyError, authorize_tool
from dialux_mcp.handlers import dispatch
from dialux_mcp.tool_schemas import TOOL_SCHEMAS


def test_read_and_session_actions_need_no_confirmation(monkeypatch):
    monkeypatch.delenv("DIALUX_AI_WORKSPACE", raising=False)
    assert (
        authorize_tool("catalog_search_local", {}, status="implemented", kind="read") == {}
    )
    assert authorize_tool(
        "dialux_select_mode", {"mode": "OutputMode"}, status="partial", kind="action"
    ) == {
        "mode": "OutputMode",
        "user_confirmed": True,
    }




def test_workspace_cannot_be_the_live_dialux_projects_folder(tmp_path, monkeypatch):
    live_projects = tmp_path / "DIALux" / "Projects" / "AI-Scratch"
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(live_projects))
    with pytest.raises(ExecutionPolicyError, match="live DIALux Projects"):
        authorize_tool(
            "facade_build_rgb_gldf",
            {"output_path": str(live_projects / "new.gldf")},
            status="implemented",
            kind="write",
        )


def test_open_working_copy_uses_default_workspace_subfolder(tmp_path, monkeypatch):
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path / "scratch"))
    result = authorize_tool(
        "dialux_open_working_copy",
        {"project_path": "C:/Projects/source.evo"},
        status="partial",
        kind="action",
    )
    assert result["work_dir"] == str((tmp_path / "scratch" / "working-copies").resolve())
    assert result["user_confirmed"] is True


def test_open_working_copy_rejects_destination_outside_workspace(tmp_path, monkeypatch):
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path / "scratch"))
    with pytest.raises(ExecutionPolicyError, match="inside DIALUX_AI_WORKSPACE"):
        authorize_tool(
            "dialux_open_working_copy",
            {"project_path": "source.evo", "work_dir": str(tmp_path / "outside")},
            status="partial",
            kind="action",
        )


def test_file_outputs_must_be_new_and_inside_workspace(tmp_path, monkeypatch):
    root = tmp_path / "scratch"
    root.mkdir()
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(root))
    output = root / "new-package.gldf"
    result = authorize_tool(
        "facade_build_rgb_gldf",
        {"output_path": str(output)},
        status="implemented",
        kind="write",
    )
    assert result["output_path"] == str(output.resolve())
    output.write_text("existing", encoding="utf-8")
    with pytest.raises(ExecutionPolicyError, match="overwrite"):
        authorize_tool(
            "facade_build_rgb_gldf",
            {"output_path": str(output)},
            status="implemented",
            kind="write",
        )


def test_file_outputs_outside_workspace_are_denied(tmp_path, monkeypatch):
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path / "scratch"))
    with pytest.raises(ExecutionPolicyError, match="inside DIALUX_AI_WORKSPACE"):
        authorize_tool(
            "dialux_prepare_import_handoff",
            {"output_manifest_path": str(tmp_path / "outside.json")},
            status="implemented",
            kind="write",
        )


def test_persistent_catalog_import_is_denied_by_default(monkeypatch):
    monkeypatch.delenv("DIALUX_AI_ALLOW_CATALOG_IMPORT", raising=False)
    with pytest.raises(ExecutionPolicyError, match="changes the DIALux catalog"):
        authorize_tool(
            "dialux_import_luminaire_file",
            {"file_path": "fixture.ies"},
            status="partial",
            kind="action",
        )


def test_persistent_catalog_import_uses_standing_local_permission(monkeypatch):
    monkeypatch.setenv("DIALUX_AI_ALLOW_CATALOG_IMPORT", "1")
    result = authorize_tool(
        "dialux_import_luminaire_file",
        {"file_path": "fixture.ies"},
        status="partial",
        kind="action",
    )
    assert result["user_confirmed"] is True
    assert "user_confirmed" not in TOOL_SCHEMAS["dialux_import_luminaire_file"]["properties"]


def test_cli_dispatch_cannot_bypass_workspace_policy(monkeypatch):
    monkeypatch.delenv("DIALUX_AI_WORKSPACE", raising=False)
    result = dispatch(
        "facade_build_rgb_gldf",
        {"output_path": "C:/outside/package.gldf", "channels": []},
    )
    assert result["ok"] is False
    assert result["error"]["code"] == "EXECUTION_POLICY_BLOCKED"


def test_planned_native_write_remains_unsupported():
    result = dispatch("dialux_place_luminaires", {})
    assert result["ok"] is False
    assert result["error"]["code"] == "CAPABILITY_UNSUPPORTED"
