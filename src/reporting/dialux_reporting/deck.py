"""Render a self-contained, print-to-PDF HTML deck from a DIALux report snapshot.

The deck is a *presentation layer over native DIALux numbers*: every value shown was
read from the report produced by DIALux (``provenance: native-dialux-report``). The
deck itself performs no calculation and must not be read as one. Images (thumbnails
exported from the ``.evo``) are embedded as base64 so the single ``.html`` file can be
moved and printed without external assets.
"""

from __future__ import annotations

import base64
import html
from pathlib import Path

_CSS = """
:root{
  --ink:#1b2430;--muted:#5d6b7a;--line:#dbe2ea;--bg:#f6f8fb;--card:#fff;
  --accent:#0b6bcb;--pass:#1f9d55;--fail:#d64545;--warn:#c98a00;
  --shadow:0 1px 2px rgba(16,24,40,.06),0 8px 24px rgba(16,24,40,.06);
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:"Segoe UI",Inter,system-ui,Arial,sans-serif;line-height:1.45}
.deck{max-width:1180px;margin:0 auto;padding:24px}
.slide{background:var(--card);border:1px solid var(--line);border-radius:14px;
  padding:36px 40px;margin:0 0 26px;box-shadow:var(--shadow);position:relative}
.slide.cover{background:linear-gradient(135deg,#0b6bcb,#0a4a8f);color:#fff;border:0}
.cover .eyebrow{letter-spacing:.14em;text-transform:uppercase;font-size:12px;opacity:.85}
.cover h1{font-size:44px;margin:14px 0 6px;line-height:1.1}
.cover .meta{opacity:.9;font-size:15px}
.badge{display:inline-block;background:rgba(255,255,255,.16);
  border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:6px 12px;
  font-size:12px;margin-top:18px}
.cover .prov{position:absolute;right:40px;bottom:28px;font-size:11px;opacity:.75;
  max-width:46%;text-align:right}
h2.section{font-size:26px;margin:0 0 4px}
.sub{color:var(--muted);font-size:14px;margin:0 0 22px}
.grid{display:grid;gap:14px}
.kpis{grid-template-columns:repeat(5,1fr)}
.kpi{border:1px solid var(--line);border-radius:12px;padding:16px}
.kpi .v{font-size:26px;font-weight:700}
.kpi .l{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.checks{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0 22px}
.pill{display:flex;gap:10px;align-items:center;border-radius:999px;padding:8px 14px;
  font-size:13px;border:1px solid var(--line);background:#fbfcfe}
.pill .dot{width:9px;height:9px;border-radius:50%}
.pill.pass .dot{background:var(--pass)}
.pill.fail .dot{background:var(--fail)}
.pill.pass{border-color:#bfe6cf;background:#f2fbf6}
.pill.fail{border-color:#f3c9c9;background:#fdf3f3}
.pill b{font-weight:700}
.metrics{grid-template-columns:repeat(3,1fr)}
.metric{border:1px solid var(--line);border-radius:12px;padding:16px}
.metric .l{font-size:12px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.metric .v{font-size:24px;font-weight:700;margin:4px 0 6px}
.metric .bar{height:8px;background:#eef2f7;border-radius:99px;overflow:hidden}
.metric .bar>span{display:block;height:100%;border-radius:99px}
.metric .t{font-size:12px;color:var(--muted);margin-top:6px}
.props{grid-template-columns:repeat(4,1fr);margin-top:20px}
.prop{border-top:2px solid var(--line);padding:10px 2px}
.prop .l{font-size:11px;color:var(--muted);text-transform:uppercase;letter-spacing:.06em}
.prop .v{font-size:16px;font-weight:600}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:10px 12px;border-bottom:1px solid var(--line)}
th{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
tbody tr:hover{background:#fafcff}
.gallery{display:grid;grid-template-columns:repeat(2,1fr);gap:16px}
figure{margin:0;border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#fff}
figure img{width:100%;display:block}
figcaption{padding:8px 12px;font-size:12px;color:var(--muted);background:#fbfcfe}
.note{font-size:12px;color:var(--muted);margin-top:18px;border-top:1px dashed var(--line);
  padding-top:12px}
.foot{font-size:12px;color:var(--muted);text-align:center;margin:8px 0 40px}
@media print{
  @page{size:A4 landscape;margin:0}
  body{background:#fff}
  .deck{padding:0;max-width:none}
  .slide{border:0;border-radius:0;box-shadow:none;margin:0;break-after:page;
    page-break-after:always;min-height:210mm}
  .slide:last-child,.foot{break-after:auto;page-break-after:auto}
}
"""


def _esc(value: object) -> str:
    return html.escape("" if value is None else str(value))


def _num(value: object, unit: str = "", digits: int = 1) -> str:
    if value is None:
        return "—"
    try:
        number = float(value)
    except (TypeError, ValueError):
        return _esc(value)
    if number.is_integer() and digits <= 1:
        text = f"{int(number)}"
    else:
        text = f"{number:.{digits}f}"
    return f"{text}{(' ' + unit) if unit else ''}"


def _pct_of(value: object, target: object) -> float:
    try:
        v = float(value)
        t = float(target)
    except (TypeError, ValueError):
        return 0.0
    if t <= 0:
        return 0.0
    return max(0.0, min(1.0, v / t))


def _data_uri(path: Path) -> str | None:
    try:
        data = path.read_bytes()
    except OSError:
        return None
    ext = path.suffix.lower()
    mime = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".gif": "image/gif",
    }.get(ext, "application/octet-stream")
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def _cover(report: dict) -> str:
    title = _esc(report.get("title") or "DIALux project")
    date = _esc(report.get("date") or "")
    created = _esc(report.get("created_with") or "Created with DIALux")
    sha = _esc((report.get("source_sha256") or "")[:12])
    source = _esc(Path(report.get("source_pdf") or "").name)
    prov = f"Source: {source} · SHA-256 {sha}…" if sha else ""
    provenance = _esc(report.get("provenance"))
    return (
        '<section class="slide cover">'
        '<div class="eyebrow">Lighting design report</div>'
        f"<h1>{title}</h1>"
        f'<div class="meta">{date} · {created}</div>'
        f'<div class="badge">Native DIALux numbers · provenance: {provenance}</div>'
        f'<div class="prov">{prov}</div>'
        "</section>"
    )


def _overview(report: dict) -> str:
    rooms = report.get("rooms") or []
    luminaires = report.get("luminaires") or []
    totals = report.get("luminaire_totals") or {}
    count = sum(int(item.get("count") or 0) for item in luminaires) or len(luminaires)
    checks = [c for room in rooms for c in (room.get("checks") or [])]
    passed = sum(1 for c in checks if c.get("passed"))
    kpis = [
        (len(rooms), "Rooms"),
        (count, "Luminaires"),
        (_num(totals.get("power_w"), "W"), "Installed power"),
        (_num(totals.get("luminous_flux_lm"), "lm"), "Luminous flux"),
        (f"{passed}/{len(checks)}", "Checks passed"),
    ]
    cards = "".join(
        f'<div class="kpi"><div class="v">{_esc(v)}</div>'
        f'<div class="l">{_esc(label)}</div></div>'
        for v, label in kpis
    )
    page_count = report.get("page_count", 0)
    parser = _esc(report.get("parser_version"))
    return (
        '<section class="slide">'
        '<h2 class="section">Project overview</h2>'
        f'<p class="sub">{len(rooms)} space(s) · {page_count} report pages · parser {parser}</p>'
        f'<div class="grid kpis">{cards}</div>'
        '<div class="note">All values were read from the DIALux-exported report. '
        "The deck is a presentation layer and performs no lighting calculation.</div>"
        "</section>"
    )


def _check_pill(check: dict) -> str:
    metric = str(check.get("metric"))
    digits = 2 if metric.startswith("uniformity") else 1
    unit = check.get("unit", "")
    label = _esc(metric)
    value = _num(check.get("value"), unit, digits)
    target = _num(check.get("target"), unit, digits)
    op = _esc(check.get("operator"))
    state = "pass" if check.get("passed") else "fail"
    return (
        f'<span class="pill {state}"><span class="dot"></span>{label} '
        f"<b>{value}</b> {op} {target}</span>"
    )


def _bar(value: object, target: object, ok: bool) -> str:
    pct = _pct_of(value, target) * 100
    colour = "var(--pass)" if ok else "var(--fail)"
    return f'<div class="bar"><span style="width:{pct:.1f}%;background:{colour}"></span></div>'


def _room_slide(room: dict) -> str:
    name = _esc(room.get("name"))
    crumbs = " · ".join(
        _esc(x) for x in (room.get("building"), room.get("storey"), room.get("light_scene")) if x
    )
    checks = "".join(_check_pill(c) for c in (room.get("checks") or [])) or (
        '<span class="pill">No pass/fail targets recorded</span>'
    )

    def ok_for(metric: str) -> bool:
        for check in room.get("checks") or []:
            if check.get("metric") == metric:
                return bool(check.get("passed"))
        return False

    em_bar = _bar(room.get("illum_avg_lx"), room.get("illum_target_lx"), ok_for("illuminance_avg"))
    u0_bar = _bar(room.get("uniformity_u0"), room.get("uniformity_target"), ok_for("uniformity_u0"))
    em_target = _num(room.get("illum_target_lx"), "lx")
    em_min = _num(room.get("illum_min_lx"), "lx")
    em_max = _num(room.get("illum_max_lx"), "lx")
    u0_target = _num(room.get("uniformity_target"), "", 2)
    g2 = _num(room.get("uniformity_g2"), "", 3)
    lpd = _num(room.get("lpd_workplane_w_m2"), "W/m²", 2)
    lpd100 = _num(room.get("lpd_workplane_per_100lx"), "W/m²/100 lx", 2)
    lpd_space = _num(room.get("lpd_space_w_m2"), "W/m²", 2)
    metrics = (
        '<div class="grid metrics">'
        '<div class="metric"><div class="l">Illuminance Ē (working plane)</div>'
        f'<div class="v">{_num(room.get("illum_avg_lx"), "lx")}</div>'
        f"{em_bar}"
        f'<div class="t">Target {em_target} · range {em_min}–{em_max}</div></div>'
        '<div class="metric"><div class="l">Uniformity U₀</div>'
        f'<div class="v">{_num(room.get("uniformity_u0"), "", 3)}</div>'
        f"{u0_bar}"
        f'<div class="t">Target ≥ {u0_target} · g₂ {g2}</div></div>'
        '<div class="metric"><div class="l">Lighting power density</div>'
        f'<div class="v">{lpd}</div>'
        f'<div class="t">{lpd100} · space {lpd_space}</div></div>'
        "</div>"
    )
    lum_count = room.get("luminaire_count")
    walls = _num(room.get("reflectance_walls_pct"), "%")
    floor = _num(room.get("reflectance_floor_pct"), "%")
    energy = _num(room.get("energy_kwh_a"), "kWh/a")
    energy_max = _num(room.get("energy_max_kwh_a"), "kWh/a")
    props = [
        ("Floor area", _num(room.get("area_m2"), "m²", 2)),
        ("Installed power", _num(room.get("power_total_w"), "W")),
        ("Luminaires", lum_count if lum_count is not None else "—"),
        ("Maintenance factor", _num(room.get("maintenance_factor"), "", 2)),
        ("Workplane height", _num(room.get("workplane_height_m"), "m", 3)),
        ("Mounting height", _num(room.get("mounting_height_m"), "m", 3)),
        ("Reflection ceiling", _num(room.get("reflectance_ceiling_pct"), "%")),
        ("Reflection walls / floor", f"{walls} / {floor}"),
        ("Glare RUG, max", _num(room.get("rug_max"), "", 0)),
        ("Energy", f"{energy} / max {energy_max}"),
    ]
    prop_html = "".join(
        f'<div class="prop"><div class="l">{_esc(k)}</div><div class="v">{_esc(v)}</div></div>'
        for k, v in props
    )
    return (
        '<section class="slide">'
        f'<h2 class="section">{name}</h2>'
        f'<p class="sub">{crumbs}</p>'
        f'<div class="checks">{checks}</div>'
        f"{metrics}"
        f'<div class="grid props">{prop_html}</div>'
        "</section>"
    )


def _luminaires_slide(report: dict) -> str | None:
    luminaires = report.get("luminaires") or []
    if not luminaires:
        return None
    totals = report.get("luminaire_totals") or {}
    row_parts: list[str] = []
    for lum in luminaires:
        row_parts.append(
            "<tr>"
            f"<td>{_esc(lum.get('index') or '')}</td>"
            f"<td>{_esc(lum.get('count') or '')}</td>"
            f"<td>{_esc(lum.get('manufacturer') or '—')}</td>"
            f"<td>{_esc(lum.get('article_no') or '—')}</td>"
            f"<td>{_esc(lum.get('article_name') or '—')}</td>"
            f"<td>{_num(lum.get('luminous_flux_lm'), 'lm')}</td>"
            f"<td>{_num(lum.get('power_w'), 'W')}</td>"
            f"<td>{_num(lum.get('efficacy_lm_per_w'), 'lm/W')}</td>"
            "</tr>"
        )
    rows = "".join(row_parts)
    total_flux = _num(totals.get("luminous_flux_lm"), "lm")
    total_power = _num(totals.get("power_w"), "W")
    total_eff = _num(totals.get("efficacy_lm_per_w"), "lm/W")
    head = (
        "<thead><tr><th>#</th><th>Qty</th><th>Manufacturer</th><th>Article no.</th>"
        "<th>Name</th><th>Flux</th><th>Power</th><th>Efficacy</th></tr></thead>"
    )
    return (
        '<section class="slide">'
        '<h2 class="section">Luminaires</h2>'
        f'<p class="sub">Total {total_flux} · {total_power} · {total_eff}</p>'
        f"<table>{head}<tbody>{rows}</tbody></table>"
        '<div class="note">Luminaire data as listed by DIALux in the exported report.</div>'
        "</section>"
    )


def _images_slide(images: list[Path]) -> str | None:
    figures = []
    for path in images:
        uri = _data_uri(path)
        if not uri:
            continue
        figures.append(
            f'<figure><img alt="{_esc(path.stem)}" src="{uri}">'
            f"<figcaption>{_esc(path.name)}</figcaption></figure>"
        )
    if not figures:
        return None
    return (
        '<section class="slide">'
        '<h2 class="section">Views & thumbnails</h2>'
        '<p class="sub">Images exported from the DIALux project container.</p>'
        f'<div class="gallery">{"".join(figures)}</div>'
        "</section>"
    )


def _footer(report: dict) -> str:
    provenance = _esc(report.get("provenance"))
    parser = _esc(report.get("parser_version"))
    return (
        f'<div class="foot">Generated by DIALux AI Studio · provenance {provenance} · '
        f"parser {parser} · presentation only, not a calculation.</div>"
    )


def render_deck(report: dict, images: list[str | Path] | None = None) -> str:
    """Return the full HTML document for a parsed report snapshot."""
    image_paths = [Path(p) for p in (images or [])]
    slides = [_cover(report), _overview(report)]
    slides += [_room_slide(room) for room in report.get("rooms") or []]
    luminaires = _luminaires_slide(report)
    if luminaires:
        slides.append(luminaires)
    images_slide = _images_slide(image_paths)
    if images_slide:
        slides.append(images_slide)
    title = _esc(report.get("title") or "DIALux report")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{title} — report</title>"
        f"<style>{_CSS}</style></head><body>"
        f'<main class="deck">{"".join(slides)}{_footer(report)}</main></body></html>'
    )


def build_deck(
    report: dict,
    out_path: str | Path,
    images: list[str | Path] | None = None,
) -> Path:
    """Write a self-contained HTML deck and return its path."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_deck(report, images), encoding="utf-8")
    return out
