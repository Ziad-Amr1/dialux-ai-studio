"""Tests for local photometry catalog loading (synthetic LDT/IES only)."""

import pytest

from dialux_lighting import CatalogError, load_catalog, parse_ies, parse_ldt, parse_photometry

LDT = "\n".join(
    [
        "Acme Lighting",
        "LDT",
        "AB-123",
        "downlight.ldt",
        "1",
        "230",
        "35.5",
        "1500",
        "4000",
        "CRI 80",
        "0 0 0",
        "180 0",
        "1",
        "90",
        "0",
    ]
    + ["0"] * 30
)

IES = "\n".join(
    [
        "IESNA:LM-63-2002",
        "[TEST] SYNTHETIC",
        "[MANUFAC] Example Co",
        "TILT=NONE",
        "1 2500 1 5 1 2 2 0.1 0.1 0.1",
        "1 1 45",
        "0 22.5 45 67.5 90",
        "0 45 90 135 180",
        "100 90 70 40 0",
        "100 90 70 40 0",
    ]
)


def test_parse_ldt_header():
    lum = parse_ldt(LDT, "acme.ldt")
    assert lum.format == "ldt"
    assert lum.manufacturer == "Acme Lighting"
    assert lum.article_no == "AB-123"
    assert lum.provenance == "local-user-photometry"


def test_parse_ies_header():
    lum = parse_ies(IES, "example.ies")
    assert lum.format == "ies"
    assert lum.manufacturer == "Example Co"
    assert lum.lamp_count == 1
    assert lum.luminous_flux_lm == 2500


def test_load_catalog_dir_and_skip_bad(tmp_path):
    (tmp_path / "a.ldt").write_text(LDT, encoding="utf-8")
    (tmp_path / "b.ies").write_text(IES, encoding="utf-8")
    (tmp_path / "bad.ies").write_text("not photometry", encoding="utf-8")
    (tmp_path / "ignore.txt").write_text("x", encoding="utf-8")

    catalog = load_catalog(tmp_path)
    assert catalog.count == 2
    assert {lum.format for lum in catalog.luminaires} == {"ldt", "ies"}
    assert len(catalog.skipped) == 1
    assert catalog.provenance == "local-user-photometry"


def test_parse_photometry_rejects_unsupported_and_missing(tmp_path):
    bad = tmp_path / "x.xyz"
    bad.write_text("x", encoding="utf-8")
    with pytest.raises(CatalogError):
        parse_photometry(bad)
    with pytest.raises(CatalogError):
        parse_photometry(tmp_path / "missing.ldt")
