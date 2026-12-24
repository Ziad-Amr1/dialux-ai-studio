"""Local luminaire catalog abstraction.

Loads photometry files (EULUMDAT ``.ldt`` / IESNA ``.ies``) that the *user* already has
on disk. It never downloads anything, never contacts a manufacturer catalog, and never
copies/redistributes third-party photometric data. Results are tagged with their origin
so downstream proposals can carry honest provenance.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

PROVENANCE = "local-user-photometry"
PHOTOMETRY_SUFFIXES = frozenset({".ldt", ".ies"})


class CatalogError(ValueError):
    """The catalog source or a photometry file could not be read."""


@dataclass(frozen=True)
class Luminaire:
    name: str
    source_file: str
    format: str
    manufacturer: str | None = None
    article_no: str | None = None
    luminous_flux_lm: float | None = None
    power_w: float | None = None
    lamp_count: int | None = None
    provenance: str = PROVENANCE

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Catalog:
    root: str
    luminaires: list[Luminaire] = field(default_factory=list)
    skipped: list[dict] = field(default_factory=list)
    provenance: str = PROVENANCE

    @property
    def count(self) -> int:
        return len(self.luminaires)

    def to_dict(self) -> dict:
        return {
            "root": self.root,
            "count": len(self.luminaires),
            "luminaires": [lum.to_dict() for lum in self.luminaires],
            "skipped": self.skipped,
            "provenance": self.provenance,
        }


def _first_float(text: str) -> float | None:
    match = re.search(r"-?\d+(?:[.,]\d+)?", text)
    if not match:
        return None
    try:
        return float(match.group(0).replace(",", "."))
    except ValueError:
        return None


def _first_int(text: str) -> int | None:
    value = _first_float(text)
    return int(value) if value is not None else None


def parse_ldt(text: str, source: str = "") -> Luminaire:
    """Read the header lines of an EULUMDAT file; unknown fields stay ``None``."""
    lines = text.splitlines()
    if len(lines) < 10:
        raise CatalogError(f"too short for an EULUMDAT file: {source or 'input'}")
    manufacturer = lines[0].strip() or None
    article_no = lines[2].strip() or None
    name = (article_no or manufacturer or Path(source).stem or "Unnamed luminaire").strip()

    flux = None
    lamps = None
    power = None
    for line in lines[:25]:
        low = line.lower()
        if "lamp" in low and flux is None:
            candidate = _first_float(line.rsplit(" ", 1)[-1])
            if candidate and candidate > 100:
                flux = candidate
        if lamps is None and re.match(r"^\s*\d+\s*$", line):
            lamps = int(line.strip())
        if "watt" in low or re.search(r"\b\d+(?:[.,]\d+)?\s*w\b", low):
            power = _first_float(line)

    return Luminaire(
        name=name,
        source_file=source,
        format="ldt",
        manufacturer=manufacturer,
        article_no=article_no,
        luminous_flux_lm=flux,
        power_w=power,
        lamp_count=lamps,
    )


def parse_ies(text: str, source: str = "") -> Luminaire:
    """Read basic header tokens of an IESNA LM-63 file; unknown fields stay ``None``."""
    head = "\n".join(text.splitlines()[:60])
    if "IESNA" not in head.upper() and "TILT=" not in head.upper():
        raise CatalogError(f"not an IESNA LM-63 file: {source or 'input'}")
    tilt = re.search(r"<tilt\s*=\s*([^>]+)>", head, re.I)
    manufacturer_tag = re.search(r"\[(?:MANUFAC|Publisher)\]\s*(.+)", head, re.I)
    manufacturer = tilt.group(1).strip() if tilt else None
    if manufacturer is None and manufacturer_tag:
        manufacturer = manufacturer_tag.group(1).strip() or None
    article_no = None
    lamp_match = re.search(r"^\s*(\d+)\s+([\d.,]+)\s+", head, re.M)
    lamps = int(lamp_match.group(1)) if lamp_match else None
    flux = _first_float(lamp_match.group(2)) if lamp_match else None
    power = None
    for line in head.splitlines():
        low = line.lower()
        if "watt" in low:
            power = _first_float(line)
    name = manufacturer or Path(source).stem or "Unnamed luminaire"
    return Luminaire(
        name=name,
        source_file=source,
        format="ies",
        manufacturer=manufacturer,
        article_no=article_no,
        luminous_flux_lm=flux,
        power_w=power,
        lamp_count=lamps,
    )


def parse_photometry(path: str | Path) -> Luminaire:
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise CatalogError(f"not a file: {p}")
    suffix = p.suffix.lower()
    if suffix not in PHOTOMETRY_SUFFIXES:
        raise CatalogError(f"unsupported photometry format: {suffix}")
    text = p.read_text(encoding="utf-8", errors="replace")
    if suffix == ".ldt":
        return parse_ldt(text, str(p))
    return parse_ies(text, str(p))


def load_catalog(path: str | Path, max_files: int = 500) -> Catalog:
    """Load user-supplied local photometry files from ``path`` (file or directory)."""
    if max_files < 1:
        raise CatalogError("max_files must be >= 1")
    p = Path(path).expanduser()
    if p.is_file():
        candidates = [p]
        root = str(p.parent.resolve())
    elif p.is_dir():
        candidates = sorted(
            f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in PHOTOMETRY_SUFFIXES
        )[:max_files]
        root = str(p.resolve())
    else:
        raise CatalogError(f"not a file or directory: {p}")

    luminaires: list[Luminaire] = []
    skipped: list[dict] = []
    for item in candidates:
        try:
            luminaires.append(parse_photometry(item))
        except (CatalogError, OSError, UnicodeError) as exc:
            skipped.append({"file": str(item), "error": str(exc)})
    return Catalog(root=root, luminaires=luminaires, skipped=skipped)
