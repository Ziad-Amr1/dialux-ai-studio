"""Deck generator tests (synthetic report data only)."""

import base64

from dialux_reporting import build_deck

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def sample_report() -> dict:
    return {
        "title": "Demo",
        "date": "2026-01-01",
        "created_with": "Created with DIALux",
        "provenance": "native-dialux-report",
        "parser_version": "0.1.0",
        "page_count": 12,
        "source_sha256": "abcdef1234567890",
        "luminaire_totals": {
            "luminous_flux_lm": 1461.0,
            "power_w": 22.9,
            "efficacy_lm_per_w": 63.8,
        },
        "luminaires": [
            {
                "index": 1,
                "count": 1,
                "manufacturer": "Acme",
                "article_no": "AB-1",
                "article_name": "Downlight",
                "luminous_flux_lm": 1461.0,
                "power_w": 22.9,
                "efficacy_lm_per_w": 63.8,
            }
        ],
        "rooms": [
            {
                "name": "Room 1",
                "building": "Building 1",
                "storey": "Storey 1",
                "light_scene": "Light scene 1",
                "area_m2": 22.5,
                "power_total_w": 22.9,
                "luminaire_count": 1,
                "illum_avg_lx": 450.0,
                "illum_target_lx": 500.0,
                "illum_min_lx": 250.0,
                "illum_max_lx": 900.0,
                "uniformity_u0": 0.65,
                "uniformity_target": 0.6,
                "uniformity_g2": 0.5,
                "lpd_workplane_w_m2": 1.5,
                "lpd_workplane_per_100lx": 1.2,
                "lpd_space_w_m2": 1.25,
                "rug_max": 16.0,
                "rug_target": 19.0,
                "energy_kwh_a": 40.0,
                "energy_max_kwh_a": 800.0,
                "maintenance_factor": 0.8,
                "reflectance_ceiling_pct": 70.0,
                "reflectance_walls_pct": 50.0,
                "reflectance_floor_pct": 20.0,
                "workplane_height_m": 0.8,
                "workplane_wall_zone_m": 0.5,
                "mounting_height_m": 2.7,
                "clearance_height_m": 2.6,
                "checks": [
                    {
                        "metric": "illuminance_avg",
                        "value": 450.0,
                        "unit": "lx",
                        "target": 500.0,
                        "operator": ">=",
                        "passed": False,
                    },
                    {
                        "metric": "uniformity_u0",
                        "value": 0.65,
                        "target": 0.6,
                        "operator": ">=",
                        "passed": True,
                    },
                ],
            }
        ],
    }


def test_deck_contains_slides_and_values(tmp_path):
    out = build_deck(sample_report(), tmp_path / "deck.html")
    html = out.read_text(encoding="utf-8")
    assert html.startswith("<!doctype html>")
    assert html.count('class="slide') == 4
    assert "Room 1" in html
    assert "450.0 lx" in html or "450 lx" in html
    assert "pill pass" in html and "pill fail" in html
    assert "Acme" in html


def test_deck_escapes_html(tmp_path):
    report = sample_report()
    report["title"] = "<script>alert(1)</script>"
    html = build_deck(report, tmp_path / "deck.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html


def test_deck_embeds_images_as_data_uri(tmp_path):
    img = tmp_path / "thumb.png"
    img.write_bytes(PNG_1PX)
    html = build_deck(sample_report(), tmp_path / "deck.html", [img]).read_text(encoding="utf-8")
    assert "data:image/png;base64," in html
    assert html.count("<figure>") == 1


def test_empty_report_does_not_crash(tmp_path):
    html = build_deck({}, tmp_path / "deck.html").read_text(encoding="utf-8")
    assert "Project overview" in html or "DIALux project" in html
