"""Tests for the MCP-style tool handler registry and capability gating."""

from dialux_mcp import dispatch, list_tools


def test_list_tools_includes_implemented_and_planned():
    tools = {t["name"]: t for t in list_tools()}
    assert tools["catalog_load_local"]["status"] == "implemented"
    assert tools["design_propose_layout"]["status"] == "implemented"
    assert tools["design_parse_requirements"]["status"] == "implemented"
    assert tools["dialux_place_luminaires"]["status"] == "planned"


def test_dispatch_layout_proposal():
    result = dispatch(
        "design_propose_layout",
        {"area": {"width_m": 10, "length_m": 6, "surface": "exterior"}, "strategy": "grid"},
        request_id="r1",
    )
    assert result["ok"] is True
    assert result["provenance"] == "external-proposal"
    assert result["request_id"] == "r1"
    assert result["data"]["native_dialux"] is False
    assert result["data"]["count"] > 0


def test_dispatch_write_tool_is_gated():
    result = dispatch("dialux_place_luminaires", {}, request_id="r2")
    assert result["ok"] is False
    assert result["error"]["code"] == "CAPABILITY_UNSUPPORTED"
    assert result["request_id"] == "r2"


def test_dispatch_unknown_and_invalid_args():
    assert dispatch("no_such_tool")["error"]["code"] == "UNKNOWN_TOOL"
    bad = dispatch("design_parse_requirements", {"requirements": "not-a-list"})
    assert bad["ok"] is False
    assert bad["error"]["code"] == "INVALID_ARGUMENTS"
    invalid = dispatch(
        "design_parse_requirements",
        {"requirements": [{"metric": "nope", "value": 1, "unit": "lx", "level": "normative"}]},
    )
    assert invalid["error"]["code"] == "REQUIREMENT_ERROR"
