"""Editable lighting plan: an external JSON model of a room and its luminaires.

The plan is not a DIALux project and nothing here touches the DIALux 3D scene. Edits are
atomic and are saved as a new revision, so earlier revisions stay available for undo.

Coordinates are metres, x/y on the floor and z up. ``rotation_deg`` is the heading of the
C0 plane, counter-clockwise from +x. ``tilt_deg`` is measured from straight down.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

SCHEMA = "dialux-ai.lighting-plan/1"


class PlanError(ValueError):
    """Invalid lighting plan or edit operation."""


def _num(source: dict[str, Any], key: str, default: float | None = None) -> float:
    value = source.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        raise PlanError(f"{key} must be a finite number")
    return float(value)


def _room(source: dict[str, Any]) -> dict[str, float]:
    room = {key: _num(source, key) for key in ("width_m", "length_m", "height_m")}
    if min(room.values()) <= 0:
        raise PlanError("room dimensions must be > 0")
    return room


def _check_inside(item: dict[str, Any], room: dict[str, float]) -> None:
    for axis, limit in (("x_m", "width_m"), ("y_m", "length_m"), ("z_m", "height_m")):
        if not 0 <= item[axis] <= room[limit]:
            raise PlanError(f"luminaire {item['id']}: {axis}={item[axis]} is outside the room")


def _find(plan: dict[str, Any], luminaire_id: str) -> dict[str, Any]:
    for item in plan["luminaires"]:
        if item["id"] == luminaire_id:
            return item
    raise PlanError(f"unknown luminaire id: {luminaire_id}")


def _apply(plan: dict[str, Any], operation: dict[str, Any]) -> None:
    op = operation.get("op")
    if op == "set_room":
        plan["room"] = _room({**plan["room"], **operation})
        return
    luminaire_id = str(operation.get("id") or "").strip()
    if not luminaire_id:
        raise PlanError(f"{op}: id is required")

    if op == "place":
        if any(item["id"] == luminaire_id for item in plan["luminaires"]):
            raise PlanError(f"luminaire id already exists: {luminaire_id}")
        ies_path = str(operation.get("ies_path") or "").strip()
        if not ies_path:
            raise PlanError("place: ies_path is required")
        plan["luminaires"].append(
            {
                "id": luminaire_id,
                "ies_path": ies_path,
                **{axis: _num(operation, axis) for axis in ("x_m", "y_m", "z_m")},
                "rotation_deg": _num(operation, "rotation_deg", 0.0) % 360,
                "tilt_deg": _num(operation, "tilt_deg", 0.0),
            }
        )
        return

    item = _find(plan, luminaire_id)
    if op == "remove":
        plan["luminaires"].remove(item)
    elif op == "move":
        for axis in ("x_m", "y_m", "z_m"):
            item[axis] = _num(operation, axis, item[axis])
        # A stored aim point is re-applied so the fixture keeps facing it.
        if "aim" in item:
            _aim(item, item["aim"])
    elif op == "rotate":
        item["rotation_deg"] = _num(operation, "rotation_deg", item["rotation_deg"]) % 360
        item["tilt_deg"] = _num(operation, "tilt_deg", item["tilt_deg"])
        item.pop("aim", None)
    elif op == "aim":
        _aim(item, {key: _num(operation, key) for key in ("aim_x_m", "aim_y_m", "aim_z_m")})
    else:
        raise PlanError(f"unknown operation: {op}")


def _aim(item: dict[str, Any], target: dict[str, float]) -> None:
    dx = target["aim_x_m"] - item["x_m"]
    dy = target["aim_y_m"] - item["y_m"]
    dz = target["aim_z_m"] - item["z_m"]
    horizontal = math.hypot(dx, dy)
    if horizontal == 0 and dz == 0:
        raise PlanError(f"luminaire {item['id']}: aim point must differ from its position")
    # Straight up or down has no heading, so the current rotation is kept.
    if horizontal > 1e-9:
        item["rotation_deg"] = math.degrees(math.atan2(dy, dx)) % 360
    item["tilt_deg"] = math.degrees(math.atan2(horizontal, -dz))
    item["aim"] = dict(target)


def edit_plan(plan: dict[str, Any], operations: list[dict[str, Any]]) -> dict[str, Any]:
    """Return an edited copy. Any failing operation rejects the whole batch."""
    updated = json.loads(json.dumps(plan))
    for index, operation in enumerate(operations):
        if not isinstance(operation, dict):
            raise PlanError(f"operation {index} must be an object")
        try:
            _apply(updated, operation)
        except PlanError as exc:
            raise PlanError(f"operation {index}: {exc}") from exc
    for item in updated["luminaires"]:
        _check_inside(item, updated["room"])
    updated["revision"] = plan["revision"] + 1
    return updated


def new_plan(
    name: str, room: dict[str, Any], luminaires: list[dict[str, Any]] | None = None
) -> dict[str, Any]:
    empty = {
        "schema": SCHEMA,
        "native_dialux": False,
        "name": name,
        "revision": 0,
        "room": _room(room),
        "luminaires": [],
    }
    operations = [{**item, "op": "place"} for item in luminaires or []]
    return {**edit_plan(empty, operations), "revision": 1}


def load_plan(path: str | Path) -> dict[str, Any]:
    try:
        plan = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PlanError(f"cannot read lighting plan: {exc}") from exc
    if not isinstance(plan, dict) or plan.get("schema") != SCHEMA:
        raise PlanError(f"not a {SCHEMA} file")
    return plan


def save_plan(plan: dict[str, Any], path: str | Path) -> str:
    """Write a new file; never overwrite an existing one."""
    target = Path(path).expanduser().resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        with target.open("x", encoding="utf-8") as stream:
            json.dump(plan, stream, indent=2, ensure_ascii=False)
    except OSError as exc:
        raise PlanError(f"cannot write lighting plan: {exc}") from exc
    return str(target)
