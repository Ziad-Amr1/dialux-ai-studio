"""Synthetic photometry tests for the external calculation engine."""
import pytest

from dialux_lighting import (
    CalculationError,
    LuminaireConfiguration,
    LuminaireInstance,
    calculate_horizontal_grid,
    candela_at,
    parse_ies_photometry,
)

SYNTHETIC_IES = """IESNA:LM-63-2002
[MANUFAC] Synthetic Test
TILT=NONE
1 1000 1 3 1 1 2 0 0 0 1 0 50
0 90 180
0
100 50 0
"""


def test_parse_ies_candela_table_and_interpolate():
    photometry = parse_ies_photometry(SYNTHETIC_IES, "synthetic.ies")
    assert photometry.lamps == 1
    assert photometry.input_watts == 50
    assert candela_at(photometry, 0, 0) == pytest.approx(100)
    assert candela_at(photometry, 90, 0) == pytest.approx(50)


def test_external_horizontal_calculation_returns_real_metrics():
    photometry = parse_ies_photometry(SYNTHETIC_IES)
    instance = LuminaireInstance(
        photometry=photometry,
        x_m=0.5,
        y_m=0.5,
        mounting_height_m=2,
    )
    result = calculate_horizontal_grid(
        [instance],
        width_m=1,
        length_m=1,
        grid_spacing_m=1,
    )
    assert result.provenance == "external-photometric-calculation"
    assert result.engine == "external-ies-point-by-point-v1"
    assert result.average_lux > 0
    assert result.minimum_lux == pytest.approx(result.average_lux)
    assert result.uniformity_u0 == pytest.approx(1)
    assert result.connected_load_w == pytest.approx(50)
    assert result.lpd_w_m2 == pytest.approx(50)


def test_maintenance_factor_and_dimming_reduce_illuminance():
    photometry = parse_ies_photometry(SYNTHETIC_IES)
    normal = LuminaireInstance(photometry, 0.5, 0.5, 2)
    dimmed = LuminaireInstance(photometry, 0.5, 0.5, 2, dimming=0.5)
    full = calculate_horizontal_grid([normal], width_m=1, length_m=1)
    reduced = calculate_horizontal_grid(
        [dimmed], width_m=1, length_m=1, maintenance_factor=0.8
    )
    assert reduced.average_lux == pytest.approx(full.average_lux * 0.4)


def test_truncated_ies_is_rejected():
    with pytest.raises(CalculationError, match="truncated"):
        parse_ies_photometry("IESNA:LM-63-2002\nTILT=NONE\n1 1000 1")


def test_variant_configuration_does_not_claim_to_rewrite_photometry():
    config = LuminaireConfiguration(
        photometry_id="sha256:synthetic",
        cct_k=4000,
        light_color_mode="rgb",
        rgb_hex="#00AACC",
    )
    data = config.to_dict()
    assert data["photometry_mutated"] is False
    assert data["cct_is_spectral_simulation"] is False
    assert data["rgb_is_photometrically_simulated"] is False


def test_invalid_rgb_and_cct_are_rejected():
    with pytest.raises(ValueError):
        LuminaireConfiguration(photometry_id="x", cct_k=30000)
    with pytest.raises(ValueError):
        LuminaireConfiguration(
            photometry_id="x", light_color_mode="rgb", rgb_hex="blue"
        )
