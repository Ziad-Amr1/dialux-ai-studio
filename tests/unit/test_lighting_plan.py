"""Lighting plan editing and the gated calculation trigger."""
from __future__ import annotations

import pytest

from dialux_lighting import PlanError, dialux_bridge, edit_plan, new_plan
from dialux_mcp import dispatch

ROOM = {"width_m": 10, "length_m": 8, "height_m": 3}
LUMINAIRE = {"id": "L1", "ies_path": "a.ies", "x_m": 2, "y_m": 2, "z_m": 3}


def test_aim_sets_heading_and_tilt_and_follows_moves():
    plan = new_plan("Office", ROOM, [LUMINAIRE])
    aimed = edit_plan(plan, [{"op": "aim", "id": "L1", "aim_x_m": 2, "aim_y_m": 5, "aim_z_m": 0}])
    item = aimed["luminaires"][0]
    assert item["rotation_deg"] == pytest.approx(90)
    assert item["tilt_deg"] == pytest.approx(45)
    moved = edit_plan(aimed, [{"op": "move", "id": "L1", "y_m": 5}])
    assert moved["luminaires"][0]["tilt_deg"] == pytest.approx(0)
    assert moved["revision"] == 3


def test_failed_batch_changes_nothing():
    plan = new_plan("Office", ROOM, [LUMINAIRE])
    with pytest.raises(PlanError, match="operation 1"):
        edit_plan(plan, [{"op": "remove", "id": "L1"}, {"op": "remove", "id": "L1"}])
    with pytest.raises(PlanError, match="outside the room"):
        edit_plan(plan, [{"op": "move", "id": "L1", "x_m": 11}])
    assert len(plan["luminaires"]) == 1


def test_tools_write_new_revisions_only(tmp_path, monkeypatch):
    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path))
    first, second = str(tmp_path / "r1.json"), str(tmp_path / "r2.json")
    created = dispatch("lighting_plan_create", {"output_path": first, "name": "A", "room": ROOM})
    assert created["ok"] is True
    args = {"plan_path": first, "output_path": second,
            "operations": [{"op": "place", **LUMINAIRE}]}
    assert dispatch("lighting_plan_edit", args)["data"]["plan"]["revision"] == 2
    assert dispatch("lighting_plan_edit", args)["error"]["code"] == "EXECUTION_POLICY_BLOCKED"
    read = dispatch("lighting_plan_read", {"plan_path": first})
    assert read["data"]["plan"]["luminaires"] == []


def test_calculation_is_denied_by_default(monkeypatch):
    monkeypatch.delenv("DIALUX_AI_ALLOW_CALCULATION", raising=False)
    result = dispatch("dialux_run_calculation", {"user_confirmed": True})
    assert result["error"]["code"] == "EXECUTION_POLICY_BLOCKED"


def test_calculation_reports_invocation_not_completion(tmp_path, monkeypatch):
    import dialux_uia

    monkeypatch.setenv("DIALUX_AI_WORKSPACE", str(tmp_path))
    monkeypatch.setenv("DIALUX_AI_ALLOW_CALCULATION", "1")
    monkeypatch.setattr(
        dialux_uia, "calculate",
        lambda **_: {"ok": True, "calculation": {"process_id": 7}},
    )
    data = dialux_bridge.run_dialux_calculation(user_confirmed=True)
    assert data["completion_verified"] is False
    assert data["native_result_readback_required"] is True
    assert dispatch("dialux_run_calculation")["ok"] is True
