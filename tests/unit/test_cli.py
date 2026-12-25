"""CLI regressions: catalogue accuracy, safe errors, and explicit serialization."""

from __future__ import annotations

import json
from argparse import Namespace

import dialux_mcp
from dialux_cli import _tool_catalog, cmd_call
from dialux_project.report_pdf import Luminaire, Room


def _args(**overrides):
    values = {
        "name": "missing_tool",
        "arguments": "{}",
        "arguments_file": None,
        "out": None,
        "debug": False,
    }
    values.update(overrides)
    return Namespace(**values)


def test_tool_catalog_names_unique_and_matches_registry():
    catalog = _tool_catalog()
    names = [tool["name"] for tool in catalog]
    assert len(names) == len(set(names))

    registry = {tool["name"]: tool for tool in dialux_mcp.list_tools()}
    assert set(names) == set(registry)
    for tool in catalog:
        source = registry[tool["name"]]
        assert tool["status"] == source["status"]
        assert tool["type"] == source["kind"]
        assert tool["notes"] == source["description"]


def test_cmd_call_unknown_tool_is_controlled(capsys):
    code = cmd_call(_args())
    captured = capsys.readouterr()
    assert code == 2
    payload = json.loads(captured.out)
    assert payload["error"]["code"] == "UNKNOWN_TOOL"


def test_cmd_call_rejects_malformed_json(capsys):
    code = cmd_call(_args(arguments="{"))
    captured = capsys.readouterr()
    assert code == 2
    assert "invalid JSON arguments" in captured.err


def test_cmd_call_requires_json_object(capsys):
    code = cmd_call(_args(arguments='["not", "an", "object"]'))
    captured = capsys.readouterr()
    assert code == 2
    assert "must be a JSON object" in captured.err


def test_cmd_call_handles_missing_argument_file(tmp_path, capsys):
    missing = tmp_path / "missing.json"
    code = cmd_call(_args(arguments_file=str(missing)))
    captured = capsys.readouterr()
    assert code == 2
    assert "cannot read arguments file" in captured.err


def test_cmd_call_expected_dispatch_failure_is_json(capsys):
    arguments = '{"area": {"width_m": 2, "length_m": 2}, "strategy": "exterior_street"}'
    code = cmd_call(_args(name="design_propose_layout", arguments=arguments))
    captured = capsys.readouterr()
    assert code == 1
    payload = json.loads(captured.out)
    assert payload["ok"] is False
    assert payload["error"]["code"] == "LAYOUT_ERROR"



def test_cmd_call_validates_schema_before_dispatch(capsys):
    code = cmd_call(_args(name="catalog_load_local", arguments="{}"))
    captured = capsys.readouterr()
    assert code == 2
    assert "invalid arguments for catalog_load_local" in captured.err


def test_cmd_call_success(monkeypatch, capsys):
    def fake_dispatch(name, arguments):
        return {"ok": True, "data": {"name": name, "arguments": arguments}}

    monkeypatch.setattr(dialux_mcp, "dispatch", fake_dispatch)
    code = cmd_call(_args(name="example_tool", arguments='{"width": 4}'))
    captured = capsys.readouterr()
    assert code == 0
    assert json.loads(captured.out)["data"]["arguments"] == {"width": 4}


def test_report_objects_have_explicit_serializers():
    room = Room(name="Room 1", area_m2=12.5)
    luminaire = Luminaire(count=2, power_w=15.0)

    assert room.to_dict()["name"] == "Room 1"
    assert room.to_dict()["area_m2"] == 12.5
    assert isinstance(room.to_dict()["checks"], list)
    assert luminaire.to_dict()["count"] == 2
    assert luminaire.to_dict()["power_w"] == 15.0
