"""Golden-file tests for small synthetic DIALux-style PDF reports."""

from __future__ import annotations

import base64
from pathlib import Path

from dialux_project.report_pdf import parse_report_pdf

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def _materialize(name: str, tmp_path: Path) -> Path:
    encoded = (FIXTURES / f"{name}.pdf.b64").read_text(encoding="ascii").strip()
    target = tmp_path / f"{name}.pdf"
    target.write_bytes(base64.b64decode(encoded, validate=True))
    return target


def test_complete_pdf_fixture_extracts_room_fields(tmp_path):
    report = parse_report_pdf(_materialize("synthetic_complete", tmp_path))
    assert report.page_count == 1
    assert report.title == "Synthetic Fixture Project"
    assert len(report.rooms) == 1
    assert report.rooms[0].name == "Room 1"
    assert report.rooms[0].area_m2 == 10.0
    assert report.rooms[0].power_total_w == 12.5
    assert isinstance(report.to_dict()["rooms"][0], dict)


def test_incomplete_pdf_fixture_preserves_unknown_values(tmp_path):
    report = parse_report_pdf(_materialize("synthetic_incomplete", tmp_path))
    assert report.page_count == 1
    assert len(report.rooms) == 1
    assert report.rooms[0].name == "Room A"
    assert report.rooms[0].power_total_w is None
    assert report.rooms[0].area_m2 == 8.0


def test_pdf_without_results_has_no_inferred_checks(tmp_path):
    report = parse_report_pdf(_materialize("synthetic_no_results", tmp_path))
    assert report.page_count == 1
    assert len(report.rooms) == 1
    assert report.rooms[0].checks == []
