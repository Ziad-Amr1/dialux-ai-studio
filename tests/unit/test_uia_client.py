"""UI bridge tests: allow-list, path confinement, and JSON contract (no DIALux needed)."""

import subprocess

import pytest

from dialux_uia import client


class FakeCompleted:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


@pytest.fixture
def fake_env(monkeypatch):
    monkeypatch.setattr(client.sys, "platform", "win32")
    monkeypatch.setattr(client.shutil, "which", lambda name: "pwsh.exe")
    monkeypatch.setattr(client, "script_path", lambda: __import__("pathlib").Path("x.ps1"))
    calls = {}

    def fake_run(argv, **kwargs):
        calls["argv"] = argv
        calls["kwargs"] = kwargs
        action = argv[argv.index("-Action") + 1]
        return FakeCompleted(stdout=f'{{"ok": true, "action": "{action}"}}')

    monkeypatch.setattr(client.subprocess, "run", fake_run)
    return calls


def test_status_builds_fixed_argv(fake_env):
    result = client.run_action("status")
    assert result == {"ok": True, "action": "status"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "status"
    assert argv[0] == "pwsh.exe"
    assert not fake_env["kwargs"].get("shell", False)


def test_version_probe_is_allow_listed_and_read_only(fake_env):
    result = client.version()
    assert result == {"ok": True, "action": "version"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "version"
    assert not fake_env["kwargs"].get("shell", False)


def test_unknown_action_rejected(fake_env):
    with pytest.raises(client.UiaError):
        client.run_action("run-arbitrary-code")


def test_invalid_mode_rejected(fake_env):
    with pytest.raises(client.UiaError):
        client.run_action("select-mode", mode="DoEvil")


def test_valid_mode_passes(fake_env):
    client.select_mode("OutputMode")
    assert "OutputMode" in fake_env["argv"]


def test_live_project_is_only_passed_as_copy_source(tmp_path, fake_env):
    live = tmp_path / "DIALux" / "Projects" / "p.evo"
    live.parent.mkdir(parents=True)
    live.write_bytes(b"x")
    client.open_copy(live)
    argv = fake_env["argv"]
    assert argv[argv.index("-Evo") + 1] == str(live.resolve())
    assert "-AllowOriginal" not in argv
    with pytest.raises(client.UiaError, match="permanently disabled"):
        client.open_copy(live, allow_original=True)


def test_missing_file_rejected(tmp_path, fake_env):
    with pytest.raises(client.UiaError):
        client.open_copy(tmp_path / "nope.evo")


def test_non_json_output_raises(fake_env, monkeypatch):
    monkeypatch.setattr(
        client.subprocess, "run", lambda argv, **kw: FakeCompleted(stdout="not json")
    )
    with pytest.raises(client.UiaError):
        client.run_action("status")


def test_empty_output_raises(fake_env, monkeypatch):
    monkeypatch.setattr(client.subprocess, "run", lambda argv, **kw: FakeCompleted(stdout=""))
    with pytest.raises(client.UiaError):
        client.run_action("status")


def test_timeout_raises(fake_env, monkeypatch):
    def boom(argv, **kw):
        raise subprocess.TimeoutExpired(cmd=argv, timeout=1)

    monkeypatch.setattr(client.subprocess, "run", boom)
    with pytest.raises(client.UiaError):
        client.run_action("status", timeout_s=1)



def test_import_luminaire_file_uses_allow_listed_native_menu_action(tmp_path, fake_env):
    photometry = tmp_path / "fixture.ies"
    photometry.write_text("IESNA:LM-63-2002", encoding="utf-8")

    result = client.import_luminaire_file(photometry, process_id=31128)

    assert result["ok"] is True
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "import-luminaire"
    assert argv[argv.index("-FilePath") + 1] == str(photometry.resolve())
    assert argv[argv.index("-ProcessId") + 1] == "31128"


def test_import_luminaire_file_rejects_unknown_extension(tmp_path, fake_env):
    unsupported = tmp_path / "model.ifc"
    unsupported.write_text("not photometry", encoding="utf-8")

    with pytest.raises(client.UiaError):
        client.import_luminaire_file(unsupported)


def test_select_tool_uses_exact_allowlisted_automation_id(fake_env):
    result = client.select_tool("SpaceTool", process_id=31128)

    assert result == {"ok": True, "action": "select-tool"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "select-tool"
    assert argv[argv.index("-ToolId") + 1] == "SpaceTool"
    assert argv[argv.index("-ProcessId") + 1] == "31128"


def test_select_tool_rejects_unobserved_automation_id(fake_env):
    with pytest.raises(client.UiaError, match="not allow-listed"):
        client.select_tool("Save")


def test_calculation_wait_is_bounded_and_passed_to_power_shell(fake_env):
    client.calculate(wait_seconds=45, process_id=31128)

    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "calculate"
    assert argv[argv.index("-WaitSeconds") + 1] == "45"
    assert argv[argv.index("-ProcessId") + 1] == "31128"


def test_calculation_wait_rejects_unbounded_values(fake_env):
    with pytest.raises(client.UiaError, match="between 1 and 600"):
        client.calculate(wait_seconds=601)


def test_invoke_tool_action_passes_only_an_owner_captured_pair(fake_env):
    result = client.invoke_tool_action(
        "LuminaireArrangementTool",
        "aid_DrawPoint",
        process_id=31128,
        wait_seconds=45,
    )

    assert result == {"ok": True, "action": "invoke-tool-action"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "invoke-tool-action"
    assert argv[argv.index("-ToolId") + 1] == "LuminaireArrangementTool"
    assert argv[argv.index("-ToolActionId") + 1] == "aid_DrawPoint"
    assert argv[argv.index("-WaitSeconds") + 1] == "45"
    assert argv[argv.index("-ProcessId") + 1] == "31128"


def test_invoke_tool_action_rejects_cross_tool_or_unverified_pairs(fake_env):
    with pytest.raises(client.UiaError, match="not allow-listed"):
        client.invoke_tool_action("SpaceTool", "aid_DrawPoint")
    with pytest.raises(client.UiaError, match="approved actions"):
        client.invoke_tool_action("IfcExportTool", "aid_ExportIfc")


def test_project_tree_inspection_is_a_read_only_action(fake_env):
    result = client.inspect_project_tree(process_id=31128)

    assert result == {"ok": True, "action": "inspect-project-tree"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "inspect-project-tree"
    assert argv[argv.index("-ProcessId") + 1] == "31128"
    assert "-ToolActionId" not in argv


def test_import_menu_inspection_is_read_only(fake_env):
    result = client.inspect_import_menu(process_id=31128)

    assert result == {"ok": True, "action": "inspect-import-menu"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "inspect-import-menu"
    assert argv[argv.index("-ProcessId") + 1] == "31128"
    assert "-FilePath" not in argv


def test_active_luminaire_inspection_is_read_only(fake_env):
    result = client.inspect_active_luminaire(process_id=31128)

    assert result == {"ok": True, "action": "inspect-active-luminaire"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "inspect-active-luminaire"
    assert argv[argv.index("-ProcessId") + 1] == "31128"
    assert "-ToolActionId" not in argv


def test_report_save_menu_inspection_is_read_only(fake_env):
    result = client.inspect_report_save_menu(process_id=31128)

    assert result == {"ok": True, "action": "inspect-report-save-menu"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "inspect-report-save-menu"
    assert argv[argv.index("-ProcessId") + 1] == "31128"
    assert "-FilePath" not in argv


def test_report_save_menu_action_is_in_the_client_allow_list(fake_env):
    result = client.inspect_report_save_menu(process_id=31128)

    assert result == {"ok": True, "action": "inspect-report-save-menu"}
    argv = fake_env["argv"]
    assert argv[argv.index("-Action") + 1] == "inspect-report-save-menu"
    assert argv[argv.index("-ProcessId") + 1] == "31128"
