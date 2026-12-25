"""Parse a DIALux-exported PDF report into a structured project snapshot.

DIALux evo can export its own report as PDF (Output -> page selection -> PDF). That
report is the *supported* machine-readable surface for results: it carries room
geometry summaries, reflection factors, luminaire lists and the calculated
illuminance/uniformity/glare/energy values. This module reads that text back with
``pypdf`` and reconstructs a neutral snapshot.

It reads only DIALux's own rendered output. It never decodes undocumented binary
internals (``ProjectData.dat`` / ``*.rsl``), which stay behind ADR-0003. Values keep
their provenance: the snapshot is tagged ``native-dialux-report``.

The parser is deliberately tolerant: DIALux reflows report text per build and
locale, so labels are matched in a few known shapes and any value that cannot be
read is left ``None`` rather than guessed.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

PARSER_VERSION = "0.1.0"
PROVENANCE = "native-dialux-report"


class DialuxReportError(ValueError):
    """The file is not a readable PDF report."""


@dataclass
class Luminaire:
    index: int | None = None
    count: int | None = None
    manufacturer: str | None = None
    article_no: str | None = None
    article_name: str | None = None
    luminous_flux_lm: float | None = None
    power_w: float | None = None
    efficacy_lm_per_w: float | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Room:
    name: str
    building: str | None = None
    storey: str | None = None
    light_scene: str | None = None
    area_m2: float | None = None
    power_total_w: float | None = None
    luminaire_count: int | None = None
    illum_avg_lx: float | None = None
    illum_target_lx: float | None = None
    illum_min_lx: float | None = None
    illum_max_lx: float | None = None
    uniformity_u0: float | None = None
    uniformity_target: float | None = None
    uniformity_g2: float | None = None
    lpd_workplane_w_m2: float | None = None
    lpd_workplane_per_100lx: float | None = None
    lpd_space_w_m2: float | None = None
    lpd_space_per_100lx: float | None = None
    rug_max: float | None = None
    rug_target: float | None = None
    energy_kwh_a: float | None = None
    energy_max_kwh_a: float | None = None
    maintenance_factor: float | None = None
    reflectance_ceiling_pct: float | None = None
    reflectance_walls_pct: float | None = None
    reflectance_floor_pct: float | None = None
    workplane_height_m: float | None = None
    workplane_wall_zone_m: float | None = None
    mounting_height_m: float | None = None
    clearance_height_m: float | None = None
    checks: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ProjectReport:
    title: str | None = None
    date: str | None = None
    created_with: str | None = None
    page_count: int = 0
    luminaire_totals: dict = field(default_factory=dict)
    luminaires: list[Luminaire] = field(default_factory=list)
    rooms: list[Room] = field(default_factory=list)
    source_pdf: str | None = None
    source_sha256: str | None = None
    parser_version: str = PARSER_VERSION
    provenance: str = PROVENANCE

    def to_dict(self) -> dict:
        return asdict(self)


_NUM = r"-?\d+(?:[.,]\d+)?"
_BREADCRUMB = re.compile(
    r"^(?P<building>[^·(]+?)\s*·\s*(?P<storey>[^·(]+?)"
    r"(?:\s*·\s*(?P<room>[^·(]+?))?"
    r"(?:\s*\((?P<scene>[^)]+)\))?\s*$"
)


def _f(value: str | None) -> float | None:
    if value is None:
        return None
    cleaned = value.replace(",", ".").strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def _first_number(patterns: list[str], text: str) -> float | None:
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return _f(match.group(1))
    return None


def _breadcrumb(lines: list[str]) -> dict | None:
    for line in lines[:5]:
        if " · " in line:
            match = _BREADCRUMB.match(line)
            if match:
                return {k: (v.strip() if v else None) for k, v in match.groupdict().items()}
    return None


def _section(lines: list[str]) -> str:
    for line in lines[1:5]:
        lowered = line.lower()
        if any(
            key in lowered
            for key in (
                "room list",
                "luminaire list",
                "summary",
                "working plane",
                "calculation objects",
                "product data sheet",
                "description",
            )
        ):
            return line
    return ""


def _room_key(ctx: dict | None) -> tuple:
    if not ctx:
        return (None, None, None)
    return (ctx.get("building"), ctx.get("storey"), ctx.get("room"))


def _get_room(report: ProjectReport, ctx: dict | None) -> Room | None:
    if not ctx or not ctx.get("room"):
        return None
    key = _room_key(ctx)
    for room in report.rooms:
        if (room.building, room.storey, room.name) == key:
            if ctx.get("scene") and not room.light_scene:
                room.light_scene = ctx["scene"]
            return room
    room = Room(
        name=ctx["room"].strip(),
        building=ctx.get("building"),
        storey=ctx.get("storey"),
        light_scene=ctx.get("scene"),
    )
    report.rooms.append(room)
    return room


def _parse_room_list(page: str, ctx: dict | None, report: ProjectReport) -> None:
    lines = _lines(page)
    start = next((i for i, ln in enumerate(lines) if "room list" in ln.lower()), 0) + 1
    pending: str | None = None
    room: Room | None = None
    i = start
    while i < len(lines):
        line = lines[i]
        nxt = lines[i + 1] if i + 1 < len(lines) else ""
        if line == "Ptotal":
            if pending:
                room = _get_room(report, {"building": ctx.get("building") if ctx else None,
                                          "storey": ctx.get("storey") if ctx else None,
                                          "room": pending,
                                          "scene": ctx.get("scene") if ctx else None})
            if room is not None:
                room.power_total_w = _f(re.search(rf"({_NUM})", nxt).group(1)) if re.search(
                    rf"({_NUM})", nxt
                ) else None
            pending = None
            i += 2
            continue
        if line == "ARoom" and room is not None:
            m = re.search(rf"({_NUM})", nxt)
            room.area_m2 = _f(m.group(1)) if m else None
            i += 2
            continue
        if line == "Lighting power density" and room is not None:
            space = re.search(rf"({_NUM}) W/m² = ({_NUM}) W/m²/100 lx \(Space\)", nxt)
            wp_line = lines[i + 2] if i + 2 < len(lines) else ""
            wp = re.search(
                rf"({_NUM}) W/m² = ({_NUM}) W/m²/100 lx \(Working plane\)", wp_line
            )
            if space:
                room.lpd_space_w_m2 = _f(space.group(1))
                room.lpd_space_per_100lx = _f(space.group(2))
            if wp:
                room.lpd_workplane_w_m2 = _f(wp.group(1))
                room.lpd_workplane_per_100lx = _f(wp.group(2))
            i += 3
            continue
        if line.startswith("Ēperpendicular") and room is not None:
            m = re.search(rf"({_NUM})", nxt)
            room.illum_avg_lx = _f(m.group(1)) if m else None
            i += 2
            continue
        if line.lower().startswith("pcs."):
            i += 1
            if i < len(lines) and room is not None:
                m = re.match(r"^(\d+)\s+(.+)$", lines[i])
                if m:
                    room.luminaire_count = int(m.group(1))
            break
        if line and not line.isdigit():
            pending = line
        i += 1


def _parse_summary(
    page: str, ctx: dict | None, report: ProjectReport, has_results: bool
) -> None:
    room = _get_room(report, ctx)
    if room is None:
        return
    text = page.replace(" \n", "\n")
    found = {
        "maintenance_factor": _first_number([rf"Maintenance factor\s+({_NUM})"], text),
        "reflectance_ceiling_pct": _first_number([rf"Ceiling:\s*({_NUM})\s*%"], text),
        "reflectance_walls_pct": _first_number([rf"Walls:\s*({_NUM})\s*%"], text),
        "reflectance_floor_pct": _first_number([rf"Floor:\s*({_NUM})\s*%"], text),
        "area_m2": _first_number([rf"Ground area\s+({_NUM})\s*m²"], text),
        "workplane_wall_zone_m": _first_number(
            [rf"Wall zone Working plane\s+({_NUM})\s*m"], text
        ),
        "workplane_height_m": _first_number(
            [rf"Height Working plane\s+({_NUM})\s*m"], text
        ),
        "mounting_height_m": _first_number([rf"Mounting height\s+({_NUM})\s*m"], text),
        "clearance_height_m": _first_number([rf"Clearance height\s+({_NUM})\s*m"], text),
    }
    for attr, value in found.items():
        if value is not None:
            setattr(room, attr, value)

    if not has_results:
        return

    m = re.search(rf"Ēperpendicular\s+({_NUM})\s*lx\s*≥\s*({_NUM})\s*lx", text)
    if m:
        room.illum_avg_lx = _f(m.group(1))
        room.illum_target_lx = _f(m.group(2))
    m = re.search(rf"Uo \(g1\)\s+({_NUM})\s*≥\s*({_NUM})", text)
    if m:
        room.uniformity_u0 = _f(m.group(1))
        room.uniformity_target = _f(m.group(2))
    m = re.search(rf"RUG, max\s+({_NUM})\s*≤\s*({_NUM})", text)
    if m:
        room.rug_max = _f(m.group(1))
        room.rug_target = _f(m.group(2))
    m = re.search(
        rf"Consumption\s+({_NUM})\s*kWh/a\s+max\.\s*({_NUM})\s*kWh/a", text
    )
    if m:
        room.energy_kwh_a = _f(m.group(1))
        room.energy_max_kwh_a = _f(m.group(2))

    lpd = re.findall(
        rf"Lighting power density\s+({_NUM})\s*W/m²\s*[–-]\s*\n?\s*"
        rf"({_NUM})\s*W/m²/100 lx",
        text,
    )
    if lpd:
        room.lpd_workplane_w_m2 = room.lpd_workplane_w_m2 or _f(lpd[0][0])
        room.lpd_workplane_per_100lx = room.lpd_workplane_per_100lx or _f(lpd[0][1])
    m = re.search(
        rf"Space\s+Lighting power density\s+({_NUM})\s*W/m²\s*[–-]\s*({_NUM})\s*W/m²/100 lx",
        text,
    )
    if m:
        room.lpd_space_w_m2 = _f(m.group(1))
        room.lpd_space_per_100lx = _f(m.group(2))

    _update_checks(room)


def _parse_working_plane(page: str, ctx: dict | None, report: ProjectReport) -> None:
    room = _get_room(report, ctx)
    if room is None:
        return
    text = page
    m = re.search(rf"Height:\s*({_NUM})\s*m,\s*Wall zone:\s*({_NUM})\s*m", text)
    if m:
        room.workplane_height_m = _f(m.group(1))
        room.workplane_wall_zone_m = _f(m.group(2))
    m = re.search(
        rf"({_NUM}) lx\s*\(≥\s*({_NUM}) lx\).*?"
        rf"({_NUM}) lx\s+({_NUM}) lx\s+({_NUM})\s*\(≥\s*({_NUM})\)\s*({_NUM})",
        text,
        re.DOTALL,
    )
    if m:
        room.illum_avg_lx = room.illum_avg_lx or _f(m.group(1))
        room.illum_target_lx = room.illum_target_lx or _f(m.group(2))
        room.illum_min_lx = _f(m.group(3))
        room.illum_max_lx = _f(m.group(4))
        room.uniformity_u0 = room.uniformity_u0 or _f(m.group(5))
        room.uniformity_target = room.uniformity_target or _f(m.group(6))
        room.uniformity_g2 = _f(m.group(7))
    _update_checks(room)


def _update_checks(room: Room) -> None:
    checks: list[dict] = []
    if room.illum_avg_lx is not None and room.illum_target_lx is not None:
        checks.append(
            {
                "metric": "illuminance_avg",
                "value": room.illum_avg_lx,
                "unit": "lx",
                "target": room.illum_target_lx,
                "operator": ">=",
                "passed": room.illum_avg_lx >= room.illum_target_lx,
            }
        )
    if room.uniformity_u0 is not None and room.uniformity_target is not None:
        checks.append(
            {
                "metric": "uniformity_u0",
                "value": room.uniformity_u0,
                "target": room.uniformity_target,
                "operator": ">=",
                "passed": room.uniformity_u0 >= room.uniformity_target,
            }
        )
    if room.rug_max is not None and room.rug_target is not None:
        checks.append(
            {
                "metric": "rug_max",
                "value": room.rug_max,
                "target": room.rug_target,
                "operator": "<=",
                "passed": room.rug_max <= room.rug_target,
            }
        )
    if room.energy_kwh_a is not None and room.energy_max_kwh_a is not None:
        checks.append(
            {
                "metric": "energy_kwh_a",
                "value": room.energy_kwh_a,
                "unit": "kWh/a",
                "target": room.energy_max_kwh_a,
                "operator": "<=",
                "passed": room.energy_kwh_a <= room.energy_max_kwh_a,
            }
        )
    room.checks = checks


def _parse_luminaire_list(page: str, report: ProjectReport) -> None:
    text = page
    totals: dict = {}
    m = re.search(
        rf"Φtotal\s*\n\s*({_NUM})\s*lm\s*\n\s*Ptotal\s*\n\s*({_NUM})\s*W"
        rf"\s*\n\s*Luminous efficacy\s*\n\s*({_NUM})\s*lm/W",
        text,
    )
    if m:
        totals = {
            "luminous_flux_lm": _f(m.group(1)),
            "power_w": _f(m.group(2)),
            "efficacy_lm_per_w": _f(m.group(3)),
        }
        report.luminaire_totals.update(totals)

    lines = _lines(text)
    for i, line in enumerate(lines):
        m = re.match(
            rf"^([A-Za-z0-9\-.]+?)({_NUM}) W ({_NUM}) lm ({_NUM}) lm/W(\d+) (.+)$", line
        )
        if not m:
            continue
        vendor = m.group(6).strip()
        parts = vendor.rsplit(" ", 1)
        flux = _f(m.group(3))
        efficacy = _f(m.group(4))
        power = _f(m.group(2))
        if flux is not None and efficacy:
            power = round(flux / efficacy, 3)
        continuation: list[str] = []
        for extra in lines[i + 1 :]:
            if re.search(r"\b(lm/W|lx|W/m²|kWh/a)\b", extra) or extra.isdigit():
                break
            continuation.append(extra)
        article_name = " ".join(continuation) or None
        report.luminaires.append(
            Luminaire(
                count=int(m.group(5)),
                power_w=power,
                luminous_flux_lm=flux,
                efficacy_lm_per_w=efficacy,
                manufacturer=parts[0] if len(parts) == 2 else None,
                article_no=parts[1] if len(parts) == 2 else vendor,
                article_name=article_name,
            )
        )
        break


def parse_report_pages(pages: list[str], source_pdf: str | None = None) -> ProjectReport:
    report = ProjectReport(page_count=len(pages), source_pdf=source_pdf)
    titles: list[str] = []
    for index, page in enumerate(pages):
        lines = _lines(page)
        if not lines:
            continue
        title_line = next(
            (
                line
                for line in lines
                if not line.lower().startswith(("date", "created with"))
            ),
            "",
        )
        if title_line:
            titles.append(title_line)
        if index == 0:
            m = re.search(r"Date\s+(\d{4}-\d{2}-\d{2})", page)
            if m:
                report.date = m.group(1)
            if "Created with DIALux" in page:
                report.created_with = "Created with DIALux"
        section = _section(lines).lower()
        ctx = _breadcrumb(lines)
        if "room list" in section:
            _parse_room_list(page, ctx, report)
        elif "summary" in section:
            _parse_summary(page, ctx, report, "results" in page.lower())
        elif "working plane" in section:
            _parse_working_plane(page, ctx, report)
        elif "luminaire list" in section:
            _parse_luminaire_list(page, report)

    if titles:
        report.title = max(set(titles), key=titles.count)
    seen: set[tuple] = set()
    unique: list[Luminaire] = []
    for lum in report.luminaires:
        key = (
            lum.manufacturer,
            lum.article_no,
            round(lum.luminous_flux_lm or 0.0, 1),
            round(lum.power_w or 0.0, 1),
        )
        if key in seen:
            continue
        seen.add(key)
        lum.index = len(unique) + 1
        unique.append(lum)
    report.luminaires = unique
    for room in report.rooms:
        _update_checks(room)
    return report


def parse_report_pdf(path: str | Path) -> ProjectReport:
    """Read a DIALux-exported PDF report and return a structured snapshot."""
    p = Path(path)
    if not p.is_file():
        raise DialuxReportError(f"not a file: {p}")
    try:
        import pypdf
    except ImportError as exc:  # pragma: no cover - dependency guard
        raise DialuxReportError(
            "pypdf is required to read PDF reports: pip install pypdf"
        ) from exc
    try:
        reader = pypdf.PdfReader(str(p))
        if getattr(reader, "is_encrypted", False):
            reader.decrypt("")
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:  # pypdf raises many types
        raise DialuxReportError(f"cannot read PDF: {exc}") from exc
    report = parse_report_pages(pages, source_pdf=str(p))
    report.title = report.title or None
    report.date = report.date or None
    report.source_sha256 = _sha256(p)
    report.parser_version = PARSER_VERSION
    report.provenance = PROVENANCE
    return report


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def utc_now() -> str:
    return datetime.now(UTC).isoformat()
