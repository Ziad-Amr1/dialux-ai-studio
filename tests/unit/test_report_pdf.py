"""Parser tests use synthetic DIALux-report text (no proprietary PDF committed)."""

from pathlib import Path

import pytest

from dialux_project.report_pdf import (
    DialuxReportError,
    parse_report_pages,
    parse_report_pdf,
)

COVER = "Date 2026-01-01\nCreated with DIALux\nProject"

ROOM_LIST = """Project
Building 1 · Storey 1 (Light scene 1)
Room list
9
Room 1
Ptotal
12.5 W
ARoom
10.00 m²
Lighting power density
1.25 W/m² = 1.00 W/m²/100 lx (Space)
1.50 W/m² = 1.20 W/m²/100 lx (Working plane)
Ēperpendicular (Working plane)
450.0 lx
pcs. Manufacturer Article No. ΦLuminairePArticle name
2 Acme AB-1
Downlight"""

SUMMARY_PROPS = """Project
Building 1 · Storey 1 · Room 1 (Light scene 1)
Summary
13
Maintenance factor 0.80 (fixed)
Reflection factors Ceiling: 70.0 %,
Walls: 50.0 %,
Floor: 20.0 %
Ground area 10.00 m²
Wall zone Working plane 0.500 m
Height Working plane 0.800 m
Mounting height 2.700 m
Clearance height 2.600 m"""

SUMMARY_RESULTS = """Project
Building 1 · Storey 1 · Room 1 (Light scene 1)
Summary
14
Results
Working plane Ēperpendicular 450.0 lx ≥ 500 lx
Uo (g1) 0.65 ≥ 0.60
Lighting power density 1.50 W/m² –
1.20 W/m²/100 lx –
Glare valuation(1) RUG, max 16 ≤ 19
Energy estimation(2) Consumption 40.0 kWh/a max. 800 kWh/a
Space Lighting power density 1.25 W/m² –
1.00 W/m²/100 lx –"""

WORKING_PLANE = """Project
Building 1 · Storey 1 · Room 1 (Light scene 1)
Working plane (Room 1)
20
Height: 0.800 m, Wall zone: 0.500 m
450.0 lx
(≥ 500 lx)
250.0 lx 900.0 lx 0.65
(≥ 0.60)
0.50 WP1"""

LUMINAIRE_LIST = """Project
Luminaire list
5
Φtotal
2922 lm
Ptotal
25.0 W
Luminous efficacy
116.9 lm/W
IndexLuminous efficacyΦPpcs. Manufacturer Article No. Article name
ERD292.9 W 1461 lm 116.9 lm/W2 Acme AB-1
Downlight"""


def build_pages() -> list[str]:
    return [COVER, ROOM_LIST, SUMMARY_PROPS, SUMMARY_RESULTS, WORKING_PLANE, LUMINAIRE_LIST]


def test_parses_rooms_luminaires_and_checks():
    report = parse_report_pages(build_pages(), source_pdf="synthetic.pdf")
    assert report.title == "Project"
    assert report.date == "2026-01-01"
    assert report.page_count == 6

    assert len(report.rooms) == 1
    room = report.rooms[0]
    assert room.name == "Room 1"
    assert room.building == "Building 1"
    assert room.storey == "Storey 1"
    assert room.light_scene == "Light scene 1"
    assert room.area_m2 == 10.0
    assert room.power_total_w == 12.5
    assert room.luminaire_count == 2
    assert room.illum_avg_lx == 450.0
    assert room.illum_target_lx == 500.0
    assert room.illum_min_lx == 250.0
    assert room.illum_max_lx == 900.0
    assert room.uniformity_u0 == 0.65
    assert room.uniformity_g2 == 0.5
    assert room.rug_max == 16.0
    assert room.rug_target == 19.0
    assert room.energy_kwh_a == 40.0
    assert room.maintenance_factor == 0.8
    assert room.reflectance_ceiling_pct == 70.0
    assert room.reflectance_walls_pct == 50.0
    assert room.reflectance_floor_pct == 20.0
    assert room.mounting_height_m == 2.7
    assert room.clearance_height_m == 2.6

    passed = {c["metric"]: c["passed"] for c in room.checks}
    assert passed == {
        "illuminance_avg": False,
        "uniformity_u0": True,
        "rug_max": True,
        "energy_kwh_a": True,
    }

    assert len(report.luminaires) == 1
    lum = report.luminaires[0]
    assert lum.count == 2
    assert lum.manufacturer == "Acme"
    assert lum.article_no == "AB-1"
    assert lum.luminous_flux_lm == 1461.0
    assert lum.power_w == pytest.approx(12.5, abs=0.01)
    assert lum.article_name == "Downlight"
    assert report.luminaire_totals["power_w"] == 25.0


def test_empty_pages_are_tolerated():
    report = parse_report_pages([])
    assert report.rooms == []
    assert report.title is None


def test_missing_and_non_pdf_raise(tmp_path):
    with pytest.raises(DialuxReportError):
        parse_report_pdf(tmp_path / "nope.pdf")
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"not a pdf")
    with pytest.raises(DialuxReportError):
        parse_report_pdf(bad)


REAL_REPORT = (
    Path(__file__).resolve().parents[2]
    / "artifacts"
    / "experiments"
    / "first-dialux-project"
    / "work"
    / "light.pdf"
)


@pytest.mark.skipif(not REAL_REPORT.exists(), reason="real DIALux report not present")
def test_real_report_if_available():
    report = parse_report_pdf(REAL_REPORT)
    assert report.rooms and report.rooms[0].illum_avg_lx == 84.6
    assert report.rooms[0].uniformity_u0 == 0.023
    assert report.provenance == "native-dialux-report"
