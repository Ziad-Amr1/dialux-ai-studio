"""Read-only inspection of a DIALux ``.evo`` file *container*.

Scope (verified on a real 5.14.1.2 project, see docs/reports/FIRST_REAL_PROJECT_EXPERIMENT.md):
an ``.evo`` file is a ZIP archive. This module only reports what is directly observable:
file metadata, SHA-256, ZIP entry names/sizes, the plain-XML ``ArchiveInfo/ArchiveInfo.xml``,
and which ``Project/Results/*`` groups exist.

It deliberately does NOT parse ``ProjectData.dat`` or ``*.rsl`` (binary, undocumented) and
therefore cannot say how many rooms/luminaires a project has or what its results are.
It never writes to the inspected file and refuses to open anything that is not a ZIP.
"""

from __future__ import annotations

import hashlib
import json
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path


class EvoArchiveError(ValueError):
    """The file is missing or not a readable .evo (ZIP) container."""


@dataclass(frozen=True)
class FileMetadata:
    path: str
    size_bytes: int
    modified_utc: str
    sha256: str


@dataclass(frozen=True)
class ArchiveInfo:
    title: str
    version: str
    min_compatible_version: str
    create_time: str
    modified_time: str
    unique_name: str


@dataclass(frozen=True)
class EvoInventory:
    file: FileMetadata
    info: ArchiveInfo | None
    entry_count: int
    entries: list[dict] = field(default_factory=list)
    result_groups: list[str] = field(default_factory=list)
    has_project_data: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def file_metadata(path: Path) -> FileMetadata:
    stat = path.stat()
    return FileMetadata(
        path=str(path),
        size_bytes=stat.st_size,
        modified_utc=datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
        sha256=sha256_of(path),
    )


def _text(root: ET.Element, tag: str) -> str:
    node = root.find(tag)
    return (node.text or "") if node is not None else ""


def parse_archive_info(xml_bytes: bytes) -> ArchiveInfo:
    root = ET.fromstring(xml_bytes)  # noqa: S314 - local user file, no external entities in ElementTree
    return ArchiveInfo(
        title=_text(root, "Title"),
        version=_text(root, "Version"),
        min_compatible_version=_text(root, "MinCompatibleVersion"),
        create_time=_text(root, "CreateTime"),
        modified_time=_text(root, "ModifiedTime"),
        unique_name=_text(root, "UniqueName"),
    )


_GROUP = re.compile(r"^Project/Results/([^/]+)/")


def inspect_evo(path: str | Path) -> EvoInventory:
    """Return an inventory of the container. Opens the file read-only."""
    p = Path(path)
    if not p.is_file():
        raise EvoArchiveError(f"not a file: {p}")
    if not zipfile.is_zipfile(p):
        raise EvoArchiveError(f"not a ZIP container: {p}")
    meta = file_metadata(p)
    with zipfile.ZipFile(p, "r") as archive:
        infos = archive.infolist()
        entries = [
            {"name": i.filename, "size": i.file_size, "compressed": i.compress_size}
            for i in infos
            if not i.is_dir()
        ]
        info = None
        if "ArchiveInfo/ArchiveInfo.xml" in archive.namelist():
            info = parse_archive_info(archive.read("ArchiveInfo/ArchiveInfo.xml"))
        groups = sorted({m.group(1) for i in infos if (m := _GROUP.match(i.filename))})
        has_data = "Project/ProjectData/ProjectData.dat" in archive.namelist()
    return EvoInventory(
        file=meta,
        info=info,
        entry_count=len(entries),
        entries=entries,
        result_groups=groups,
        has_project_data=has_data,
    )


_IMAGE_MAGIC = {
    b"\x89PNG\r\n\x1a\n": ".png",
    b"\xff\xd8\xff": ".jpg",
    b"GIF87a": ".gif",
    b"GIF89a": ".gif",
}
_SKIP_SUFFIXES = (".dat", ".rsl")


def _sniff_extension(data: bytes) -> str | None:
    for magic, ext in _IMAGE_MAGIC.items():
        if data.startswith(magic):
            return ext
    return None


def _classify(name: str, data: bytes) -> tuple[str, str] | None:
    lowered = name.lower()
    if lowered.endswith(".xml"):
        return "xml", ".xml"
    if lowered.endswith(".json"):
        return "json", ".json"
    if lowered.endswith(_SKIP_SUFFIXES):
        return None
    ext = _sniff_extension(data)
    if ext:
        return "image", ext
    return None


def _safe_relative(name: str) -> Path:
    parts = [p for p in name.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    if not parts:
        raise EvoArchiveError(f"unsafe archive entry: {name!r}")
    return Path(*parts)


def extract_readable(path: str | Path, out_dir: str | Path) -> dict:
    """Copy only text (XML/JSON) and image entries of an .evo to ``out_dir``.

    Binary payloads (``*.dat``, ``*.rsl``, ``ScenegraphScene``) are skipped on purpose:
    they are undocumented and out of scope until ADR-0003 is lifted. Entry names are
    sanitised so extraction can never escape ``out_dir``.
    """
    p = Path(path)
    if not p.is_file() or not zipfile.is_zipfile(p):
        raise EvoArchiveError(f"not a ZIP container: {p}")
    destination = Path(out_dir)
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    extracted: list[dict] = []
    with zipfile.ZipFile(p, "r") as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            data = archive.read(info.filename)
            classified = _classify(info.filename, data)
            if classified is None:
                continue
            kind, ext = classified
            rel = _safe_relative(info.filename)
            if rel.suffix.lower() != ext:
                rel = rel.with_suffix(rel.suffix + ext)
            target = (root / rel).resolve()
            if root not in target.parents and target != root:
                raise EvoArchiveError(f"unsafe archive entry: {info.filename!r}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            extracted.append(
                {
                    "entry": info.filename,
                    "file": str(target),
                    "kind": kind,
                    "size": len(data),
                }
            )
    manifest = {
        "source_evo": str(p),
        "out_dir": str(destination),
        "entry_count": len(extracted),
        "extracted": extracted,
    }
    (destination / "manifest.json").write_text(
        json.dumps(manifest, indent=2), encoding="utf-8"
    )
    return manifest
