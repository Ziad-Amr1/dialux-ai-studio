from __future__ import annotations

import pytest

from dialux_lighting.calculation import IesPhotometry
from dialux_lighting.catalog import Catalog, Luminaire
from dialux_lighting.catalog_intelligence import search_local_catalog
from dialux_lighting.facade import (
    FacadeGeometry,
    FacadeLightingError,
    FacadeLuminaire,
    calculate_facade_grid,
    detect_hotspots,
)


def photometry() -> IesPhotometry:
    return IesPhotometry(
        source_file="test-wallwasher.ies",
        lamps=1,
        lumens_per_lamp=1000,
        candela_multiplier=1,
        photometric_type=1,
        units_type=2,
        width_m=0.1,
        length_m=0.2,
        height_m=0.1,
        input_watts=10,
        vertical_angles_deg=(0.0, 90.0, 180.0),
        horizontal_angles_deg=(0.0, 90.0, 180.0, 270.0),
        candela=((100.0, 100.0, 100.0),) * 4,
    )


def fixture(**overrides) -> FacadeLuminaire:
    values = {
        "photometry": photometry(),
        "luminaire_type": "wall_washer",
        "x_m": 2.0,
        "y_m": 0.0,
        "z_m": 0.5,
        "aim_x_m": 0.0,
        "aim_y_m": 0.0,
        "aim_z_m": 0.5,
    }
    values.update(overrides)
    return FacadeLuminaire(**values)


def test_facade_grid_calculates_direct_vertical_illuminance() -> None:
    result = calculate_facade_grid(
        FacadeGeometry(width_m=1, height_m=1, grid_spacing_m=1),
        [fixture()],
    )
    assert result.engine == "external-facade-vertical-v1"
    assert result.point_count == 1
    assert result.average_vertical_lux == pytest.approx(100.0 * 2.0 / (4.25**1.5))
    assert result.uniformity_u0 == pytest.approx(1.0)
    assert result.provenance == "external-photometric-calculation"


def test_facade_grid_applies_maintenance_factor_and_dimming() -> None:
    result = calculate_facade_grid(
        FacadeGeometry(width_m=1, height_m=1, grid_spacing_m=1),
        [fixture(dimming=0.5)],
        maintenance_factor=0.8,
    )
    assert result.average_vertical_lux == pytest.approx(
        100.0 * 2.0 / (4.25**1.5) * 0.5 * 0.8
    )


def test_facade_rejects_non_type_c_photometry() -> None:
    source = photometry()
    non_type_c = IesPhotometry(**{**source.__dict__, "photometric_type": 2})
    with pytest.raises(FacadeLightingError, match="Type-C"):
        calculate_facade_grid(
            FacadeGeometry(width_m=1, height_m=1),
            [fixture(photometry=non_type_c)],
        )


def test_facade_rejects_invalid_aim_point() -> None:
    with pytest.raises(FacadeLightingError, match="aim point"):
        calculate_facade_grid(
            FacadeGeometry(width_m=1, height_m=1),
            [fixture(aim_x_m=2.0, aim_y_m=0.0, aim_z_m=0.5)],
        )


def test_local_catalog_search_filters_and_ranks_known_metadata() -> None:
    catalog = Catalog(
        root="/catalog",
        luminaires=[
            Luminaire(
                "A",
                "/catalog/a.ies",
                "ies",
                manufacturer="Acme",
                luminous_flux_lm=1200,
                power_w=12,
            ),
            Luminaire(
                "B",
                "/catalog/b.ldt",
                "ldt",
                manufacturer="Acme",
                luminous_flux_lm=1000,
                power_w=8,
            ),
            Luminaire(
                "C",
                "/catalog/c.ies",
                "ies",
                manufacturer="Other",
                luminous_flux_lm=900,
                power_w=9,
            ),
        ],
    )
    result = search_local_catalog(catalog, manufacturer="acme", sort_by="efficacy")
    assert result["count"] == 2
    assert result["results"][0]["name"] == "B"
    assert result["results"][0]["efficacy_lm_w"] == pytest.approx(125.0)


def test_hotspot_detection_requires_global_and_local_prominence() -> None:
    samples = [
        {"x_m": float(x), "z_m": float(z), "vertical_lux": 100.0 if (x, z) == (1, 1) else 10.0}
        for z in range(3)
        for x in range(3)
    ]
    hotspots = detect_hotspots(
        samples,
        x_count=3,
        z_count=3,
        average_lux=20.0,
        global_threshold_ratio=1.8,
        local_prominence_ratio=1.25,
    )
    assert len(hotspots) == 1
    assert hotspots[0]["x_m"] == 1.0
    assert hotspots[0]["z_m"] == 1.0
    assert hotspots[0]["local_prominence"] == pytest.approx(10.0)


def test_rgb_preview_is_returned_only_when_every_fixture_has_rgb() -> None:
    facade = FacadeGeometry(width_m=1, height_m=1, grid_spacing_m=1)
    red = calculate_facade_grid(facade, [fixture(rgb_hex="#FF0000")])
    assert red.rgb_preview_grid[0]["rgb_hex"] is not None
    assert red.luminaire_summary[0]["colour_mode"] == "relative_additive_srgb_preview"

    no_colour = calculate_facade_grid(facade, [fixture()])
    assert no_colour.rgb_preview_grid[0]["rgb_hex"] is None
    assert no_colour.luminaire_summary[0]["colour_mode"] == "metadata_only"


def test_luminaire_type_analysis_uses_real_fixture_positions() -> None:
    result = calculate_facade_grid(
        FacadeGeometry(width_m=3, height_m=1, grid_spacing_m=1),
        [
            fixture(x_m=2.0, luminaire_type="linear"),
            fixture(x_m=2.0, y_m=0.5, luminaire_type="linear"),
        ],
    )
    analysis = result.type_analysis[0]
    assert analysis["luminaire_type"] == "linear"
    assert analysis["fixture_count"] == 2
    assert analysis["distribution_source"] == "each_fixture_vendor_ies_photometry"
    assert analysis["mounting_positions_along_facade_m"] == [0.0, 0.5]
    assert analysis["mean_spacing_m"] == pytest.approx(0.5)


def test_facade_reports_measured_photometry_distribution_summary() -> None:
    result = calculate_facade_grid(
        FacadeGeometry(width_m=1, height_m=1, grid_spacing_m=1),
        [fixture(luminaire_type="floodlight")],
    )
    summary = result.luminaire_summary[0]["photometry_summary"]
    assert summary["photometric_type"] == 1
    assert summary["peak_mean_candela"] == pytest.approx(100.0)
    assert summary["vertical_half_peak_span_deg"] == pytest.approx(180.0)
    assert summary["c0_to_c180_asymmetry_ratio"] == pytest.approx(1.0)


def test_fixture_type_reports_mounting_setback_and_aiming() -> None:
    result = calculate_facade_grid(
        FacadeGeometry(width_m=1, height_m=1, grid_spacing_m=1),
        [fixture(luminaire_type="grazing")],
    )
    mounting = result.luminaire_summary[0]["mounting_summary"]
    assert mounting["setback_from_facade_m"] == pytest.approx(2.0)
    assert mounting["mounting_height_above_facade_base_m"] == pytest.approx(0.5)
    assert "surface texture" in mounting["type_specific_review"]


def test_facade_layout_proposal_generates_explicit_positions_and_external_result() -> None:
    from dialux_lighting.facade import propose_facade_layout

    proposal = propose_facade_layout(
        FacadeGeometry(width_m=1, height_m=1, grid_spacing_m=1),
        photometry(),
        luminaire_type="wall_washer",
        count=1,
        setback_m=2,
        mounting_height_m=0.5,
        aim_height_m=0.5,
        margin_m=0.1,
    )
    assert proposal["native_dialux"] is False
    assert proposal["provenance"] == "external-facade-layout-proposal"
    assert proposal["layout"]["count"] == 1
    placement = proposal["placements"][0]
    assert placement["position_m"]["x"] == pytest.approx(2.0)
    assert placement["position_m"]["y"] == pytest.approx(0.5)
    assert placement["aim_point_m"]["x"] == pytest.approx(0.0)
    assert proposal["external_calculation"]["provenance"] == "external-photometric-calculation"


def test_facade_layout_proposal_rejects_non_exterior_setback() -> None:
    from dialux_lighting.facade import propose_facade_layout

    with pytest.raises(FacadeLightingError, match="setback_m"):
        propose_facade_layout(
            FacadeGeometry(width_m=1, height_m=1),
            photometry(),
            luminaire_type="wall_washer",
            count=1,
            setback_m=0,
            mounting_height_m=0.5,
            aim_height_m=0.5,
        )


def test_facade_optimizer_is_bounded_and_reports_external_provenance() -> None:
    from dialux_lighting.facade import optimize_facade_aiming

    facade = FacadeGeometry(width_m=1, height_m=1, grid_spacing_m=1)
    initial = fixture()
    baseline = calculate_facade_grid(facade, [initial])
    optimized = optimize_facade_aiming(
        facade,
        [initial],
        target_average_lux=baseline.average_vertical_lux,
        minimum_uniformity_u0=1.0,
        max_iterations=2,
        aim_step_m=0.5,
    )
    assert optimized["native_dialux"] is False
    assert optimized["provenance"] == "external-facade-optimization"
    assert optimized["optimization_scope"] == "aim_points_only"
    assert optimized["final"]["all_targets_met"] is True
    assert optimized["evaluations"] >= 1
    assert optimized["final"]["score"] <= optimized["initial"]["score"]


def test_facade_optimizer_requires_at_least_one_target() -> None:
    from dialux_lighting.facade import optimize_facade_aiming

    with pytest.raises(FacadeLightingError, match="at least one lighting target"):
        optimize_facade_aiming(
            FacadeGeometry(width_m=1, height_m=1),
            [fixture()],
        )
