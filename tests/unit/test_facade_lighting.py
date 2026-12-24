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
