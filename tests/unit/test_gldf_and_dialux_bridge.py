from __future__ import annotations

import json
import zipfile
from pathlib import Path
from defusedxml import ElementTree as ET

import pytest

from dialux_lighting.dialux_bridge import (
    DialuxBridgeError,
    prepare_dialux_import_handoff,
)
from dialux_lighting.gldf import GldfError, RgbChannel, build_rgb_gldf, validate_gldf_package


IES = """IESNA:LM-63-2002
[MANUFAC] Test Manufacturer
TILT=NONE
1 1000 1 3 1 1 2 0.1 0.2 0.1 1 0 10
0 90 180
0
100 50 0
"""


def make_rgb_inputs(root: Path) -> tuple[RgbChannel, ...]:
    channels = []
    for colour in ("Red", "Green", "Blue"):
        ies = root / f"{colour.lower()}.ies"
        spectrum = root / f"{colour.lower()}.txt"
        ies.write_text(IES, encoding="utf-8")
        spectrum.write_text("380 0.1\n500 1.0\n780 0.05\n", encoding="utf-8")
        channels.append(
            RgbChannel(
                name=colour,
                photometry_path=str(ies),
                spectrum_path=str(spectrum),
                rated_luminous_flux_lm=100,
            )
        )
    return tuple(channels)


def test_build_rgb_gldf_contains_local_photometry_and_measured_spectra(tmp_path: Path) -> None:
    channels = make_rgb_inputs(tmp_path)
    output = build_rgb_gldf(
        tmp_path / "rgb-fixture.gldf",
        manufacturer="Custom test fixture",
        product_number="RGB-001",
        product_name="RGB façade projector",
        channels=channels,
        rated_input_power_w=30,
    )
    report = validate_gldf_package(output)
    assert report["valid_container"] is True
    assert report["rgb_channels"] == ["Blue", "Green", "Red"]
    with zipfile.ZipFile(output) as archive:
        assert "product.xml" in archive.namelist()
        root = ET.fromstring(archive.read("product.xml"))
        channels = root.findall(
            "./GeneralDefinitions/LightSources/MultiChannelLightSource/Channels/Channel"
        )
        assert len(channels) == 3
        assert len(root.findall("./GeneralDefinitions/Spectrums/Spectrum")) == 3
        assert len(root.findall("./GeneralDefinitions/Photometries/Photometry")) == 3


def test_gldf_rejects_missing_rgb_channel(tmp_path: Path) -> None:
    channels = make_rgb_inputs(tmp_path)[:2]
    with pytest.raises(GldfError, match="Red, Green and Blue"):
        build_rgb_gldf(
            tmp_path / "invalid.gldf",
            manufacturer="Test",
            product_number="1",
            product_name="Test RGB",
            channels=channels,
            rated_input_power_w=10,
        )


def test_gldf_rejects_non_monotonic_spectrum(tmp_path: Path) -> None:
    channels = list(make_rgb_inputs(tmp_path))
    spectrum = Path(channels[0].spectrum_path)
    spectrum.write_text("500 1\n400 0.5\n", encoding="utf-8")
    channels[0] = RgbChannel(
        name="Red",
        photometry_path=channels[0].photometry_path,
        spectrum_path=str(spectrum),
        rated_luminous_flux_lm=100,
    )
    with pytest.raises(GldfError, match="strictly increasing"):
        build_rgb_gldf(
            tmp_path / "invalid.gldf",
            manufacturer="Test",
            product_number="1",
            product_name="Test RGB",
            channels=tuple(channels),
            rated_input_power_w=10,
        )


def test_dialux_handoff_validates_ifc_and_creates_manifest(tmp_path: Path) -> None:
    ifc = tmp_path / "model.ifc"
    ifc.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\n", encoding="utf-8")
    gldf = build_rgb_gldf(
        tmp_path / "rgb.gldf",
        manufacturer="Test manufacturer",
        product_number="RGB-001",
        product_name="RGB fixture",
        channels=make_rgb_inputs(tmp_path),
        rated_input_power_w=30,
    )
    manifest_path = tmp_path / "handoff.json"
    result = prepare_dialux_import_handoff(
        ifc_path=str(ifc),
        gldf_paths=(str(gldf),),
        output_manifest_path=str(manifest_path),
    )
    assert result["status"] == "ready_for_manual_dialux_import"
    assert len(result["gldf_packages"]) == 1
    assert result["execution_mode"] == "supported_file_exchange_with_human_handoff"
    saved = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert saved["not_automated"]
    assert saved["verification"]["native_calculation_test"] == "not_performed"


def test_dialux_handoff_rejects_non_ifc_file(tmp_path: Path) -> None:
    invalid = tmp_path / "model.txt"
    invalid.write_text("not an IFC", encoding="utf-8")
    with pytest.raises(DialuxBridgeError, match="existing IFC"):
        prepare_dialux_import_handoff(
            ifc_path=str(invalid),
            output_manifest_path=str(tmp_path / "handoff.json"),
        )
