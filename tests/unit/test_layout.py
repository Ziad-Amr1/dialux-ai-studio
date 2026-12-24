"""Tests for placement proposals and requirement schema."""

import pytest

from dialux_lighting import (
    Area,
    LayoutError,
    RequirementError,
    parse_requirements,
    propose_layout,
)


def test_grid_proposal_interior():
    area = Area(width_m=10, length_m=10, surface="interior")
    proposal = propose_layout(area, spacing_m=5, mounting_height_m=3)
    assert proposal.count == 4
    assert proposal.native_dialux is False
    assert proposal.requires_approval is True
    assert proposal.provenance == "external-proposal"
    coords = {(p.x_m, p.y_m, p.z_m) for p in proposal.placements}
    assert coords == {(2.5, 2.5, 3.0), (7.5, 2.5, 3.0), (2.5, 7.5, 3.0), (7.5, 7.5, 3.0)}


def test_perimeter_proposal_no_duplicates():
    proposal = propose_layout(Area(10, 10), strategy="perimeter", spacing_m=5)
    coords = [(p.x_m, p.y_m) for p in proposal.placements]
    assert len(coords) == len(set(coords))
    assert proposal.count == 4


def test_exterior_street_proposal_and_warnings():
    area = Area(12, 8, surface="exterior")
    proposal = propose_layout(area, strategy="exterior_street", spacing_m=5, mounting_height_m=1)
    assert proposal.count == 4
    assert any("3x mounting height" in w for w in proposal.warnings)


def test_invalid_requests():
    with pytest.raises(LayoutError):
        Area(-1, 5)
    with pytest.raises(LayoutError):
        propose_layout(Area(10, 10), strategy="exterior_street")
    with pytest.raises(LayoutError):
        propose_layout(Area(10, 10), strategy="unknown")
    with pytest.raises(LayoutError):
        propose_layout(Area(10, 10), spacing_m=0)


def test_parse_requirements_valid_and_invalid():
    parsed = parse_requirements(
        [{"metric": "illuminance_avg", "value": 500, "unit": "lx", "level": "normative"}]
    )
    assert len(parsed) == 1
    assert parsed[0].level == "normative"
    with pytest.raises(RequirementError):
        parse_requirements([{"metric": "nope", "value": 1, "unit": "lx", "level": "normative"}])
    with pytest.raises(RequirementError):
        parse_requirements([{"metric": "ugr", "value": 19, "unit": "", "level": "advisory"}])
