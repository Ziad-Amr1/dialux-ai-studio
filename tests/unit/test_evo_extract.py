"""Tests for read-only extraction of an .evo container's readable entries."""

import json
import zipfile
from pathlib import Path

import pytest

from dialux_project.evo_archive import EvoArchiveError, extract_readable

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def make_zip(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("ArchiveInfo/ArchiveInfo.xml", b"<x/>")
        z.writestr("Project/InteractionManager/ChartingManager.V1.json", b"{}")
        z.writestr("ArchiveInfo/Thumbnail.png", PNG)
        z.writestr("Project/ViewThumbnails/abc.tmp", PNG)
        z.writestr("Project/ProjectData/ProjectData.dat", b"\x00\x01")
        z.writestr("Project/Results/g/Dataillumqt0.rsl", b"\x00\x01")
        z.writestr("../escape.xml", b"<x/>")


def test_extract_only_readable_and_confined(tmp_path):
    src = tmp_path / "p.evo"
    make_zip(src)
    out = tmp_path / "out"
    manifest = extract_readable(src, out)

    names = {Path(e["file"]).name for e in manifest["extracted"]}
    assert "ArchiveInfo.xml" in names
    assert "ChartingManager.V1.json" in names
    assert "Thumbnail.png" in names
    assert "abc.tmp.png" in names
    assert not any(n.endswith((".dat", ".rsl")) for n in names)
    assert (out / "manifest.json").is_file()

    resolved_out = out.resolve()
    assert all(resolved_out in Path(e["file"]).resolve().parents for e in manifest["extracted"])

    data = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    assert data["entry_count"] == manifest["entry_count"]


def test_traversal_entry_stays_inside(tmp_path):
    src = tmp_path / "p.evo"
    make_zip(src)
    out = tmp_path / "out"
    extract_readable(src, out)
    assert (out / "escape.xml").is_file()
    assert not (tmp_path / "escape.xml").exists()


def test_non_zip_raises(tmp_path):
    bad = tmp_path / "bad.evo"
    bad.write_bytes(b"nope")
    with pytest.raises(EvoArchiveError):
        extract_readable(bad, tmp_path / "out")
