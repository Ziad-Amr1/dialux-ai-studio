"""Local tool handler registry for DIALux AI Studio.

Implements the read/proposal portion of ``docs/MCP_TOOL_SPECIFICATION.md`` as a plain
Python dispatch layer (no MCP SDK dependency yet, per Phase 0/3 plan). Every tool returns
``{ ok, data, error?, provenance, request_id }``.

Honest capability gating:
- Read + local-proposal tools are implemented here.
- DIALux write tools (place/configure/calculate/export-in-DIALux) return
  ``CAPABILITY_UNSUPPORTED`` - they are NOT faked. Native writes require the gated bridge
  (Phase 2+) and approval tokens.
- Photometry comes only from user-supplied local files; no catalog download or redistribution.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from dialux_lighting import (
    Area,
    CatalogError,
    LayoutError,
    RequirementError,
    load_catalog,
    parse_requirements,
    propose_layout,
)

UNSUPPORTED_ERROR = "CAPABILITY_UNSUPPORTED"
WRITE_TOOLS = frozenset(
    {
        "dialux_create_project",
        "dialux_create_room",
        "dialux_modify_room",
        "dialux_place_luminaires",
        "dialux_configure_luminaire",
        "dialux_configure_calculation",
        "dialux_run_calculation",
        "design_apply_proposal",
        "dialux_restore_backup",
    }
)


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    kind: str
    status: str
    handler: Callable[[dict[str, Any]], dict[str, Any]] | None
    description: str

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "kind": self.kind,
            "status": self.status,
            "description": self.description,
        }


def _ok(data: dict[str, Any], provenance: str) -> dict[str, Any]:
    return {"ok": True, "data": data, "provenance": provenance}


def _err(code: str, message: str) -> dict[str, Any]:
    return {"ok": False, "error": {"code": code, "message": message}}


def _handle_catalog_load(args: dict[str, Any]) -> dict[str, Any]:
    if not args.get("path"):
        return _err("INVALID_ARGUMENTS", "path is required")
    try:
        catalog = load_catalog(args["path"], max_files=int(args.get("max_files", 500)))
    except (CatalogError, ValueError) as exc:
        return _err("CATALOG_ERROR", str(exc))
    return _ok(catalog.to_dict(), "local-user-photometry")


def _handle_propose_layout(args: dict[str, Any]) -> dict[str, Any]:
    area_spec = args.get("area")
    if not isinstance(area_spec, dict):
        return _err("INVALID_ARGUMENTS", "area object is required")
    try:
        area = Area(
            width_m=float(area_spec["width_m"]),
            length_m=float(area_spec["length_m"]),
            name=str(area_spec.get("name", "Area")),
            surface=str(area_spec.get("surface", "interior")),
        )
        proposal = propose_layout(
            area,
            strategy=str(args.get("strategy", "grid")),
            spacing_m=float(args.get("spacing_m", 3.0)),
            mounting_height_m=float(args.get("mounting_height_m", 3.0)),
            margin_m=args.get("margin_m"),
        )
    except (LayoutError, KeyError, TypeError, ValueError) as exc:
        return _err("LAYOUT_ERROR", str(exc))
    return _ok(proposal.to_dict(), "external-proposal")


def _handle_parse_requirements(args: dict[str, Any]) -> dict[str, Any]:
    items = args.get("requirements")
    if not isinstance(items, list):
        return _err("INVALID_ARGUMENTS", "requirements list is required")
    try:
        parsed = parse_requirements(items)
    except RequirementError as exc:
        return _err("REQUIREMENT_ERROR", str(exc))
    return _ok({"requirements": [r.to_dict() for r in parsed]}, "project-target")


def _unsupported(name: str) -> Callable[[dict[str, Any]], dict[str, Any]]:
    def handler(args: dict[str, Any]) -> dict[str, Any]:
        return _err(
            UNSUPPORTED_ERROR,
            f"{name} requires the gated DIALux bridge (Phase 2+) and approval; not implemented",
        )

    return handler


def build_registry() -> dict[str, ToolDefinition]:
    entries: list[ToolDefinition] = [
        ToolDefinition(
            "dialux_list_capabilities",
            "read",
            "implemented",
            lambda a: _ok({"tools": [t.to_dict() for t in REGISTRY.values()]}, "local"),
            "List implemented, partial and planned capabilities",
        ),
        ToolDefinition(
            "catalog_load_local",
            "read",
            "implemented",
            _handle_catalog_load,
            "Load user-supplied local LDT/IES photometry files",
        ),
        ToolDefinition(
            "design_propose_layout",
            "read",
            "implemented",
            _handle_propose_layout,
            "Propose interior/exterior luminaire placements (no DIALux writes)",
        ),
        ToolDefinition(
            "design_parse_requirements",
            "read",
            "implemented",
            _handle_parse_requirements,
            "Validate tagged lighting requirements",
        ),
    ]
    for name in sorted(WRITE_TOOLS):
        entries.append(
            ToolDefinition(name, "write", "planned", _unsupported(name), "Gated DIALux write")
        )
    return {e.name: e for e in entries}


REGISTRY: dict[str, ToolDefinition] = build_registry()


def list_tools() -> list[dict[str, Any]]:
    return [tool.to_dict() for tool in REGISTRY.values()]


def dispatch(name: str, arguments: dict[str, Any] | None = None, request_id: str = "") -> dict:
    """Invoke a registered tool and attach ``request_id`` to the response."""
    args = arguments or {}
    tool = REGISTRY.get(name)
    if tool is None or tool.handler is None:
        result = _err("UNKNOWN_TOOL", f"tool not registered: {name}")
    else:
        try:
            result = tool.handler(args)
        except Exception as exc:  # pragma: no cover - defensive boundary
            result = _err("INTERNAL_ERROR", str(exc))
    result["request_id"] = request_id
    result["tool"] = name
    return result
