"""JSON schemas for the executable MCP surface.

Keep this map in lockstep with the handler registry. Planned native writes and file-writing
handlers are intentionally withheld until a verified approval-token workflow exists.
"""
from __future__ import annotations

from typing import Any

from .handlers import REGISTRY


def _object(
    properties: dict[str, Any] | None = None,
    required: tuple[str, ...] = (),
) -> dict[str, Any]:
    return {
        "type": "object",
        "properties": properties or {},
        "required": list(required),
        "additionalProperties": False,
    }


def _string(description: str | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "string"}
    if description:
        value["description"] = description
    return value


def _number(minimum: float | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "number"}
    if minimum is not None:
        value["minimum"] = minimum
    return value


def _integer(minimum: int | None = None) -> dict[str, Any]:
    value: dict[str, Any] = {"type": "integer"}
    if minimum is not None:
        value["minimum"] = minimum
    return value


AREA = _object(
    {
        "width_m": _number(0.000001),
        "length_m": _number(0.000001),
        "name": _string(),
        "surface": {"type": "string", "enum": ["interior", "exterior"]},
    },
    ("width_m", "length_m"),
)

LUMINAIRE_FOR_CALCULATION = _object(
    {
        "ies_path": _string("Path to a user-supplied IES photometry file."),
        "x_m": _number(),
        "y_m": _number(),
        "mounting_height_m": _number(0.000001),
        "rotation_deg": _number(),
        "tilt_deg": _number(),
        "dimming": {"type": "number", "exclusiveMinimum": 0, "maximum": 1},
        "quantity": _integer(1),
        "power_override_w": _number(0.000001),
    },
    ("ies_path", "x_m", "y_m", "mounting_height_m"),
)

FACADE_LUMINAIRE = _object(
    {
        "ies_path": _string("Path to a user-supplied IES photometry file."),
        "luminaire_type": _string(),
        "x_m": _number(),
        "y_m": _number(),
        "z_m": _number(),
        "aim_x_m": _number(),
        "aim_y_m": _number(),
        "aim_z_m": _number(),
        "roll_deg": _number(),
        "dimming": {"type": "number", "exclusiveMinimum": 0, "maximum": 1},
        "quantity": _integer(1),
        "cct_k": _integer(1000),
        "rgb_hex": _string(),
        "product_id": _string(),
    },
    ("ies_path", "luminaire_type", "x_m", "y_m", "z_m", "aim_x_m", "aim_y_m", "aim_z_m"),
)

TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "dialux_list_capabilities": _object(),
    "catalog_load_local": _object({"path": _string(), "max_files": _integer(1)}, ("path",)),
    "catalog_search_local": _object(
        {
            "path": _string(),
            "query": _string(),
            "manufacturer": _string(),
            "format": {"type": "string", "enum": ["ies", "ldt"]},
            "min_flux_lm": _number(0),
            "max_power_w": _number(0),
            "sort_by": {"type": "string", "enum": ["name", "flux", "power"]},
            "max_files": _integer(1),
        },
        ("path",),
    ),
    "bim_inspect_ifc_materials": _object({"ifc_path": _string()}, ("ifc_path",)),
    "bim_propose_material_plan": _object(
        {"ifc_path": _string(), "overrides": {"type": "object"}}, ("ifc_path",)
    ),
    "design_calculate_facade": _object(
        {
            "facade": _object(
                {
                    "width_m": _number(0.000001),
                    "height_m": _number(0.000001),
                    "origin_x_m": _number(),
                    "origin_y_m": _number(),
                    "origin_z_m": _number(),
                    "azimuth_deg": _number(),
                    "grid_spacing_m": _number(0.000001),
                    "name": _string(),
                },
                ("width_m", "height_m"),
            ),
            "luminaires": {"type": "array", "minItems": 1, "items": FACADE_LUMINAIRE},
            "maintenance_factor": {"type": "number", "exclusiveMinimum": 0, "maximum": 1},
            "hotspot_threshold_ratio": _number(0.000001),
            "hotspot_local_prominence_ratio": _number(0.000001),
        },
        ("facade", "luminaires"),
    ),
    "dialux_evo_version": _object(),
    "dialux_open_working_copy": _object(
        {"project_path": _string(), "work_dir": _string(), "user_confirmed": {"type": "boolean"}},
        ("project_path", "user_confirmed"),
    ),
    "dialux_import_luminaire_file": _object(
        {
            "file_path": _string(
                "Absolute path to a local .ies, .ldt, .gldf, .uld, .cib or .ltl file."
            ),
            "process_id": _integer(1),
            "user_confirmed": {"type": "boolean"},
        },
        ("file_path", "user_confirmed"),
    ),
    "dialux_select_mode": _object(
        {
            "mode": {
                "type": "string",
                "enum": [
                    "ProjectInfoMode",
                    "BuildingConstructionMode",
                    "LightingDesignMode",
                    "ResultMode",
                    "ExportMode",
                    "OutputMode",
                ],
            },
            "user_confirmed": {"type": "boolean"},
        },
        ("mode", "user_confirmed"),
    ),
    "dialux_ui_status": _object(),
    "dialux_launch": _object(
        {"executable_path": _string(), "user_confirmed": {"type": "boolean"}},
        ("executable_path", "user_confirmed"),
    ),
    "dialux_read_native_report": _object({"pdf_path": _string()}, ("pdf_path",)),
    "dialux_ui_dump": _object({"depth": _integer(1), "max_nodes": _integer(1)}),
    "design_propose_layout": _object(
        {
            "area": AREA,
            "strategy": {"type": "string", "enum": ["grid", "perimeter", "exterior_street"]},
            "spacing_m": _number(0.000001),
            "mounting_height_m": _number(0),
            "margin_m": _number(0),
        },
        ("area",),
    ),
    "design_parse_requirements": _object(
        {"requirements": {"type": "array", "items": {"type": "object"}}},
        ("requirements",),
    ),
    "luminaire_configure_variant": _object(
        {
            "photometry_id": _string(),
            "quantity": _integer(1),
            "dimming_fraction": {"type": "number", "exclusiveMinimum": 0, "maximum": 1},
            "mounting_height_m": _number(0.000001),
            "tilt_deg": _number(),
            "rotation_deg": _number(),
            "cct_k": _integer(1000),
            "cri": _integer(0),
            "light_color_mode": {"type": "string", "enum": ["white", "rgb"]},
            "rgb_hex": _string(),
            "luminous_flux_override_lm": _number(0.000001),
            "power_override_w": _number(0.000001),
        },
        ("photometry_id",),
    ),
    "design_calculate_external": _object(
        {
            "width_m": _number(0.000001),
            "length_m": _number(0.000001),
            "grid_spacing_m": _number(0.000001),
            "plane_height_m": _number(0),
            "maintenance_factor": {"type": "number", "exclusiveMinimum": 0, "maximum": 1},
            "luminaires": {
                "type": "array",
                "minItems": 1,
                "items": LUMINAIRE_FOR_CALCULATION,
            },
        },
        ("width_m", "length_m", "luminaires"),
    ),
}


def build_tool_specs() -> list[dict[str, Any]]:
    """Return callable non-file-writing registry entries with JSON input schemas."""
    executable = {
        name: tool
        for name, tool in REGISTRY.items()
        if tool.handler is not None and tool.status != "planned" and tool.kind != "write"
    }
    missing = sorted(set(executable) - set(TOOL_SCHEMAS))
    stale = sorted(set(TOOL_SCHEMAS) - set(executable))
    if missing or stale:
        raise RuntimeError(
            f"MCP schema/registry mismatch; missing schemas={missing}, stale schemas={stale}"
        )

    return [
        {
            "name": name,
            "description": f"[{tool.status.upper()}] {tool.description}",
            "inputSchema": TOOL_SCHEMAS[name],
            "status": tool.status,
            "kind": tool.kind,
        }
        for name, tool in executable.items()
    ]
