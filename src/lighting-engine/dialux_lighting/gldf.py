"""Build offline GLDF luminaire containers for DIALux evo 12+.

RGB channel data is accepted only when measured photometry and measured spectral
power-distribution files are supplied for every channel. No spectra are synthesized.
"""
from __future__ import annotations

import math
import re
import uuid
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import xml.etree.ElementTree as ET

from defusedxml import ElementTree as SafeET
from defusedxml.common import DefusedXmlException

from .catalog import CatalogError, parse_photometry

GLDF_SCHEMA = "https://gldf.io/xsd/gldf/1.0.0-rc.3/gldf.xsd"
CHANNELS = ("Red", "Green", "Blue")


class GldfError(ValueError):
    """Invalid GLDF metadata, photometry, spectrum, or container."""


@dataclass(frozen=True)
class RgbChannel:
    name: str
    photometry_path: str
    spectrum_path: str
    rated_luminous_flux_lm: float


def _safe_filename(path: Path) -> str:
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", path.name).strip("._")
    if not name:
        raise GldfError(f"cannot derive a safe filename from {path}")
    return name


def _validate_spectrum(path: Path) -> None:
    if not path.is_file():
        raise GldfError(f"spectrum file does not exist: {path}")
    rows: list[tuple[float, float]] = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        parts = line.split()
        if len(parts) != 2:
            raise GldfError(f"{path}:{line_number}: expected wavelength and intensity")
        try:
            wavelength, intensity = float(parts[0]), float(parts[1])
        except ValueError as exc:
            raise GldfError(f"{path}:{line_number}: non-numeric spectrum value") from exc
        if not math.isfinite(wavelength) or not math.isfinite(intensity):
            raise GldfError(f"{path}:{line_number}: spectrum values must be finite")
        if not 380 <= wavelength <= 780 or intensity < 0:
            raise GldfError(
                f"{path}:{line_number}: wavelength must be 380-780 nm and intensity >= 0"
            )
        rows.append((wavelength, intensity))
    if len(rows) < 2 or not any(intensity > 0 for _, intensity in rows):
        raise GldfError(f"spectrum must contain at least two rows and non-zero power: {path}")
    if any(b[0] <= a[0] for a, b in zip(rows, rows[1:], strict=False)):
        raise GldfError(f"spectrum wavelengths must be strictly increasing: {path}")


def _text(parent: ET.Element, tag: str, value: str) -> ET.Element:
    node = ET.SubElement(parent, tag)
    node.text = value
    return node


def build_rgb_gldf(
    output_path: str | Path,
    *,
    manufacturer: str,
    product_number: str,
    product_name: str,
    channels: tuple[RgbChannel, ...],
    rated_input_power_w: float,
    description: str = "RGB multi-channel luminaire with supplied measured channel spectra.",
) -> Path:
    """Create an offline .gldf ZIP container with real IES/LDT and SPD files."""
    output = Path(output_path).expanduser().resolve()
    if output.suffix.lower() != ".gldf":
        raise GldfError("output_path must use the .gldf extension")
    if not manufacturer.strip() or not product_number.strip() or not product_name.strip():
        raise GldfError("manufacturer, product_number and product_name are required")
    if not math.isfinite(rated_input_power_w) or rated_input_power_w <= 0:
        raise GldfError("rated_input_power_w must be finite and > 0")
    by_name = {channel.name.title(): channel for channel in channels}
    if set(by_name) != set(CHANNELS) or len(channels) != 3:
        raise GldfError("exactly one Red, Green and Blue channel is required")

    if output.exists():
        raise GldfError(f"refusing to overwrite an existing GLDF package: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    root = ET.Element(
        "Root",
        {
            "xmlns:xsi": "http://www.w3.org/2001/XMLSchema-instance",
            "xsi:noNamespaceSchemaLocation": GLDF_SCHEMA,
        },
    )
    header = ET.SubElement(root, "Header")
    _text(header, "Manufacturer", manufacturer.strip())
    ET.SubElement(
        header, "FormatVersion", {"major": "1", "minor": "0", "pre-release": "3"}
    )
    _text(header, "CreatedWithApplication", "DIALux AI Studio")
    _text(
        header,
        "GldfCreationTimeCode",
        datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
    )
    _text(header, "UniqueGldfId", str(uuid.uuid4()))

    general = ET.SubElement(root, "GeneralDefinitions")
    files = ET.SubElement(general, "Files")
    photometries = ET.SubElement(general, "Photometries")
    spectrums = ET.SubElement(general, "Spectrums")
    light_sources = ET.SubElement(general, "LightSources")
    emitters = ET.SubElement(general, "Emitters")
    archive_files: dict[str, Path] = {}

    for channel_name in CHANNELS:
        channel = by_name[channel_name]
        photometry_path = Path(channel.photometry_path).expanduser().resolve()
        spectrum_path = Path(channel.spectrum_path).expanduser().resolve()
        if (
            not photometry_path.is_file()
            or photometry_path.suffix.lower() not in {".ies", ".ldt"}
        ):
            raise GldfError(
                f"{channel_name}: photometry must be an existing .ies or .ldt file"
            )
        try:
            parse_photometry(photometry_path)
        except (CatalogError, OSError, UnicodeError) as exc:
            raise GldfError(f"{channel_name}: invalid photometry file: {exc}") from exc
        if (
            not math.isfinite(channel.rated_luminous_flux_lm)
            or channel.rated_luminous_flux_lm <= 0
        ):
            raise GldfError(
                f"{channel_name}: rated_luminous_flux_lm must be finite and > 0"
            )
        _validate_spectrum(spectrum_path)

        photometry_name = f"{channel_name.lower()}_{_safe_filename(photometry_path)}"
        spectrum_name = f"{channel_name.lower()}_{_safe_filename(spectrum_path)}"
        photometry_id = f"photometry_{channel_name.lower()}"
        photometry_file_id = f"photometry_file_{channel_name.lower()}"
        spectrum_id = f"spectrum_{channel_name.lower()}"
        spectrum_file_id = f"spectrum_file_{channel_name.lower()}"
        photometry_type = (
            "ldc/ies" if photometry_path.suffix.lower() == ".ies" else "ldc/eulumdat"
        )

        ET.SubElement(
            files,
            "File",
            {
                "id": photometry_file_id,
                "contentType": photometry_type,
                "type": "localFileName",
            },
        ).text = photometry_name
        ET.SubElement(
            files,
            "File",
            {
                "id": spectrum_file_id,
                "contentType": "spectrum/text",
                "type": "localFileName",
            },
        ).text = spectrum_name
        photometry = ET.SubElement(photometries, "Photometry", {"id": photometry_id})
        ET.SubElement(
            photometry, "PhotometryFileReference", {"fileId": photometry_file_id}
        )
        spectrum = ET.SubElement(spectrums, "Spectrum", {"id": spectrum_id})
        ET.SubElement(spectrum, "SpectrumFileReference", {"fileId": spectrum_file_id})
        archive_files[f"ldc/{photometry_name}"] = photometry_path
        archive_files[f"spectrum/{spectrum_name}"] = spectrum_path

    source = ET.SubElement(
        light_sources, "MultiChannelLightSource", {"id": "rgb_light_source"}
    )
    name = ET.SubElement(source, "Name")
    _text(name, "Locale", product_name.strip()).set("language", "en")
    _text(source, "RatedInputPower", f"{rated_input_power_w:.6g}")
    channels_node = ET.SubElement(source, "Channels")
    for channel_name in CHANNELS:
        channel = by_name[channel_name]
        channel_node = ET.SubElement(
            channels_node, "Channel", {"type": channel_name}
        )
        display = ET.SubElement(channel_node, "DisplayName")
        _text(display, "Locale", f"{channel_name} channel").set("language", "en")
        ET.SubElement(
            channel_node,
            "SpectrumReference",
            {"spectrumId": f"spectrum_{channel_name.lower()}"},
        )
        ET.SubElement(
            channel_node,
            "PhotometryReference",
            {"photometryId": f"photometry_{channel_name.lower()}"},
        )
        _text(
            channel_node,
            "RatedLuminousFlux",
            f"{channel.rated_luminous_flux_lm:.6g}",
        )

    emitter = ET.SubElement(emitters, "Emitter", {"id": "rgb_emitter"})
    multi_emitter = ET.SubElement(emitter, "MultiChannelLightEmitter")
    ET.SubElement(
        multi_emitter,
        "LightSourceReference",
        {"multiChannelLightSourceId": "rgb_light_source"},
    )

    products = ET.SubElement(root, "ProductDefinitions")
    metadata = ET.SubElement(products, "ProductMetaData")
    _text(metadata, "UniqueProductId", str(uuid.uuid4()))
    number = ET.SubElement(metadata, "ProductNumber")
    _text(number, "Locale", product_number.strip()).set("language", "en")
    product_title = ET.SubElement(metadata, "Name")
    _text(product_title, "Locale", product_name.strip()).set("language", "en")
    product_description = ET.SubElement(metadata, "Description")
    _text(product_description, "Locale", description.strip()).set("language", "en")
    variants = ET.SubElement(products, "Variants")
    variant = ET.SubElement(variants, "Variant", {"id": "rgb_variant"})
    variant_name = ET.SubElement(variant, "Name")
    _text(variant_name, "Locale", product_name.strip()).set("language", "en")
    geometry = ET.SubElement(variant, "Geometry")
    ET.SubElement(geometry, "EmitterReference", {"emitterId": "rgb_emitter"})

    xml_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    SafeET.fromstring(xml_bytes)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("product.xml", xml_bytes)
        for archive_name, source_path in archive_files.items():
            archive.write(source_path, archive_name)
    validate_gldf_package(output)
    return output


def validate_gldf_package(path: str | Path) -> dict[str, object]:
    """Validate ZIP layout, XML well-formedness, local references and RGB channels."""
    package = Path(path).expanduser().resolve()
    if not package.is_file() or package.suffix.lower() != ".gldf":
        raise GldfError(f"not an existing .gldf file: {package}")
    try:
        with zipfile.ZipFile(package) as archive:
            names = set(archive.namelist())
            if "product.xml" not in names:
                raise GldfError("GLDF container is missing product.xml")
            root = SafeET.fromstring(archive.read("product.xml"))
            file_nodes = root.findall("./GeneralDefinitions/Files/File")
            for node in file_nodes:
                if node.attrib.get("type") != "localFileName":
                    continue
                content_type = node.attrib.get("contentType", "")
                filename = (node.text or "").strip()
                if (
                    not content_type
                    or not filename
                    or "/" in filename
                    or "\\" in filename
                ):
                    raise GldfError("invalid local GLDF file reference")
                archive_name = f"{content_type.split('/', 1)[0]}/{filename}"
                if archive_name not in names:
                    raise GldfError(f"GLDF local file is missing: {archive_name}")
            channel_nodes = root.findall(
                "./GeneralDefinitions/LightSources/MultiChannelLightSource/Channels/Channel"
            )
            channel_types = {node.attrib.get("type") for node in channel_nodes}
            file_ids = {node.attrib.get("id") for node in file_nodes}
            photometry_ids = {
                node.attrib.get("id")
                for node in root.findall("./GeneralDefinitions/Photometries/Photometry")
            }
            spectrum_ids = {
                node.attrib.get("id")
                for node in root.findall("./GeneralDefinitions/Spectrums/Spectrum")
            }
            for node in channel_nodes:
                photometry_ref = node.find("PhotometryReference")
                spectrum_ref = node.find("SpectrumReference")
                if (
                    photometry_ref is None
                    or photometry_ref.attrib.get("photometryId") not in photometry_ids
                    or spectrum_ref is None
                    or spectrum_ref.attrib.get("spectrumId") not in spectrum_ids
                ):
                    raise GldfError(
                        "RGB channel contains an unresolved photometry or spectrum reference"
                    )
            photometry_file_refs = root.findall(
                "./GeneralDefinitions/Photometries/Photometry/PhotometryFileReference"
            )
            for node in photometry_file_refs:
                if node.attrib.get("fileId") not in file_ids:
                    raise GldfError("photometry references a missing GLDF File id")
            spectrum_file_refs = root.findall(
                "./GeneralDefinitions/Spectrums/Spectrum/SpectrumFileReference"
            )
            for node in spectrum_file_refs:
                if node.attrib.get("fileId") not in file_ids:
                    raise GldfError("spectrum references a missing GLDF File id")
            if channel_types != set(CHANNELS):
                raise GldfError("GLDF must contain exactly Red, Green and Blue channels")
            if len(channel_nodes) != 3:
                raise GldfError("GLDF contains duplicate or missing RGB channels")
    except zipfile.BadZipFile as exc:
        raise GldfError("invalid GLDF ZIP container") from exc
    except (ET.ParseError, DefusedXmlException) as exc:
        raise GldfError("GLDF product.xml is invalid or unsafe XML") from exc
    return {
        "valid_container": True,
        "xml_well_formed": True,
        "rgb_channels": sorted(channel_types),
        "file_count": len(names),
        "schema_validation": "not_performed",
        "dialux_import_validation": "not_performed",
        "path": str(package),
    }
