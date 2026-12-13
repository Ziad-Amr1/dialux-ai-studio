"""Unit tests with synthetic data only (no DIALux, no proprietary project files)."""

import json
import zipfile

import pytest
from dialux_probe.process import parse_processes

from dialux_project.evo_archive import EvoArchiveError, inspect_evo

ARCHIVE_INFO = b"""<?xml version="1.0" encoding="utf-8"?>
<ArchiveInfo><UniqueName>u</UniqueName><Title>T</Title><Version>1.2.3.4</Version>
<MinCompatibleVersion>1.2.3.0</MinCompatibleVersion>
<CreateTime>c</CreateTime><ModifiedTime>m</ModifiedTime></ArchiveInfo>"""


def make_evo(path, with_info=True):
    with zipfile.ZipFile(path, "w") as z:
        if with_info:
            z.writestr("ArchiveInfo/ArchiveInfo.xml", ARCHIVE_INFO)
        z.writestr("Project/ProjectData/ProjectData.dat", b"\x00\x01")
        z.writestr("Project/Results/Group_1_x/a.rsl", b"abc")
        z.writestr("Project/Results/Group_2_/a.rsl", b"abc")


def test_inspect_synthetic(tmp_path):
    p = tmp_path / "s.evo"
    make_evo(p)
    inv = inspect_evo(p)
    assert inv.info.version == "1.2.3.4"
    assert inv.entry_count == 4
    assert inv.result_groups == ["Group_1_x", "Group_2_"]
    assert inv.has_project_data
    assert len(inv.file.sha256) == 64


def test_inspect_does_not_modify(tmp_path):
    p = tmp_path / "s.evo"
    make_evo(p)
    before = p.read_bytes()
    inspect_evo(p)
    assert p.read_bytes() == before


def test_missing_info_is_none(tmp_path):
    p = tmp_path / "s.evo"
    make_evo(p, with_info=False)
    assert inspect_evo(p).info is None


def test_rejects_non_zip_and_missing(tmp_path):
    bad = tmp_path / "x.evo"
    bad.write_bytes(b"not a zip")
    with pytest.raises(EvoArchiveError):
        inspect_evo(bad)
    with pytest.raises(EvoArchiveError):
        inspect_evo(tmp_path / "nope.evo")


def test_parse_processes_single_and_list():
    one = {"name": "DIALux_x64", "pid": 5, "responding": True, "main_window_title": "",
           "main_window_handle": 0, "session_id": 1, "path": "p", "start_time": None,
           "file_version": "5.14.1.2"}
    p = parse_processes(json.dumps(one))[0]
    assert p.pid == 5 and not p.window_visible
    assert len(parse_processes(json.dumps([one, one]))) == 2
    assert parse_processes("") == []
