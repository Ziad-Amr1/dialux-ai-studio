"""Tests for the external calculation and luminaire configuration MCP handlers."""
from dialux_mcp import dispatch, list_tools

IES = """IESNA:LM-63-2002
[MANUFAC] Synthetic Test
TILT=NONE
1 1000 1 3 1 1 2 0 0 0 1 0 50
0 90 180
0
100 50 0
"""


def test_external_calculation_tool_is_registered_and_honest(tmp_path):
    ies_path = tmp_path / "synthetic.ies"
    ies_path.write_text(IES, encoding="utf-8")
    tools = {tool["name"]: tool for tool in list_tools()}
    assert tools["design_calculate_external"]["status"] == "implemented"
    result = dispatch(
        "design_calculate_external",
        {
            "width_m": 1,
            "length_m": 1,
            "grid_spacing_m": 1,
            "luminaires": [
                {
                    "ies_path": str(ies_path),
                    "x_m": 0.5,
                    "y_m": 0.5,
                    "mounting_height_m": 2,
                }
            ],
        },
    )
    assert result["ok"] is True
    assert result["provenance"] == "external-photometric-calculation"
    assert result["data"]["average_lux"] > 0
    assert "not a native DIALux" in result["data"]["warnings"][1]


def test_luminaire_variant_tool_keeps_photometry_unchanged():
    result = dispatch(
        "luminaire_configure_variant",
        {
            "photometry_id": "synthetic:001",
            "cct_k": 4000,
            "dimming_fraction": 0.7,
        },
    )
    assert result["ok"] is True
    assert result["data"]["photometry_mutated"] is False
    assert result["data"]["cct_is_spectral_simulation"] is False


def test_native_calculation_stays_gated():
    result = dispatch("dialux_run_calculation", {})
    assert result["ok"] is False
    assert result["error"]["code"] == "CAPABILITY_UNSUPPORTED"
