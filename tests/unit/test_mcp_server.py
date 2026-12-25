"""Tests for the MCP exposure contract without launching DIALux."""
from __future__ import annotations

from dialux_mcp.handlers import REGISTRY
from dialux_mcp.tool_schemas import TOOL_SCHEMAS, build_tool_specs


def test_every_exposed_handler_has_an_mcp_schema():
    exposed = {
        name
        for name, definition in REGISTRY.items()
        if definition.handler is not None
        and definition.status != "planned"
        and definition.kind != "write"
    }
    assert exposed == set(TOOL_SCHEMAS)


def test_planned_native_writes_are_not_exposed_but_scoped_file_writes_are():
    specs = {item["name"]: item for item in build_tool_specs()}
    unavailable = {
        name
        for name, definition in REGISTRY.items()
        if definition.status == "planned"
    }
    assert unavailable.isdisjoint(specs)
    assert specs["design_calculate_external"]["status"] == "implemented"
    assert specs["design_calculate_external"]["kind"] == "read"
    assert specs["dialux_open_working_copy"]["status"] == "partial"
    assert specs["dialux_import_luminaire_file"]["status"] == "partial"
    assert specs["facade_build_rgb_gldf"]["kind"] == "write"
    assert specs["dialux_prepare_import_handoff"]["kind"] == "write"


def test_mcp_schemas_are_closed_objects():
    for spec in build_tool_specs():
        schema = spec["inputSchema"]
        assert schema["type"] == "object"
        assert schema["additionalProperties"] is False


def test_native_calculation_remains_planned_and_gated():
    native = REGISTRY["dialux_run_calculation"]
    assert native.status == "planned"
    assert native.kind == "write"
    assert native.handler is not None
    result = native.handler({})
    assert result["ok"] is False
    assert result["error"]["code"] == "CAPABILITY_UNSUPPORTED"


def test_mcp_v2_server_registers_list_and_call_handlers():
    from dialux_mcp.server import create_server

    server = create_server()
    assert server.get_request_handler("tools/list") is not None
    assert server.get_request_handler("tools/call") is not None
