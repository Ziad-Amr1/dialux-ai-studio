"""Golden-file tests for synthetic DIALux-style PDF reports generated at test time."""

from __future__ import annotations

from pathlib import Path

from reportlab.pdfgen import canvas

from dialux_project.report_pdf import parse_report_pdf


def _materialize(name: str, lines: list[str], tmp_path: Path) -> Path:
    target = tmp_path / f"{name}.pdf"
    document = canvas.Canvas(str(target), pagesize=(595, 842), pageCompression=1)
    document.setFont("Helvetica", 9)
    y = 810
    for line in lines:
        document.drawString(40, y, line)
        y -= 16
    document.showPage()
    document.save()
    return target


def test_complete_pdf_fixture_extracts_room_fields(tmp_path):
    pdf = _materialize(
        "synthetic_complete",
        [
            "Date 2026-01-01",
            "Created with DIALux",
            "Synthetic Fixture Project",
            "Building 1 · Storey 1 · Room 1 (Light scene 1)",
            "Room list",
            "9",
            "Room 1",
            "Ptotal",
            "12.5 W",
            "ARoom",
            "10.00 m2",
            "Lighting power density",
            "1.25 W/m2 = 1.00 W/m2/100 lx (Space)",
        ],
        tmp_path,
    )
    report = parse_report_pdf(pdf)
    assert report.page_count == 1
    assert report.title == "Synthetic Fixture Project"
    assert len(report.rooms) == 1
    assert report.rooms[0].name == "Room 1"
    assert report.rooms[0].area_m2 == 10.0
    assert report.rooms[0].power_total_w == 12.5
    assert isinstance(report.to_dict()["rooms"][0], dict)


def test_incomplete_pdf_fixture_preserves_unknown_values(tmp_path):
    pdf = _materialize(
        "synthetic_incomplete",
        [
            "Date 2026-01-01",
            "Created with DIALux",
            "Synthetic Incomplete Project",
            "Building 1 · Storey 1 · Room A (Light scene 1)",
            "Room list",
            "Room A",
            "Ptotal",
            "unknown",
            "ARoom",
            "8.00 m2",
        ],
        tmp_path,
    )
    report = parse_report_pdf(pdf)
    assert report.page_count == 1
    assert len(report.rooms) == 1
    assert report.rooms[0].name == "Room A"
    assert report.rooms[0].power_total_w is None
    assert report.rooms[0].area_m2 == 8.0


def test_pdf_without_results_has_no_inferred_checks(tmp_path):
    pdf = _materialize(
        "synthetic_no_results",
        [
            "Date 2026-01-01",
            "Created with DIALux",
            "Synthetic No Results Project",
            "Building 1 · Storey 1 · Room 1 (Light scene 1)",
            "Summary",
            "Maintenance factor 0.80",
            "Ground area 8.00 m2",
        ],
        tmp_path,
    )
    report = parse_report_pdf(pdf)
    assert report.page_count == 1
    assert len(report.rooms) == 1
    assert report.rooms[0].checks == []
