"""DIALux AI Studio CLI.

Subcommands
  inspect   read-only .evo container inventory (JSON)
  extract   copy readable parts of an .evo (XML/JSON/thumbnails) to a folder
  report    parse a DIALux-exported PDF report into structured JSON
  summary   read .evo + PDF and print a concise human summary
  deck      render an HTML presentation from report JSON (+ images)
  capture   full pipeline: .evo + report PDF -> data.json + deck.html + manifest.json
  detect    detect local DIALux installation/process (read-only)
  catalog   load user-supplied local LDT/IES photometry files (no downloads)
  propose   create an interior/exterior luminaire placement proposal (no DIALux writes)
  call      dispatch a registered MCP-style tool by name (JSON arguments)
  ui        run an allow-listed UI Automation action against a running DIALux
  doctor    report environment / dependency readiness
  tools     list available CLI/MCP tool capabilities

Examples
  python scripts/dialux_ai.py capture project.evo light.pdf -o artifacts/run1
  python scripts/dialux_ai.py summary project.evo light.pdf
  python scripts/dialux_ai.py detect
  python scripts/dialux_ai.py ui --action status
"""

from __future__ import annotations

import argparse
import contextlib
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "project-engine"))
sys.path.insert(0, str(ROOT / "src" / "reporting"))
sys.path.insert(0, str(ROOT / "src" / "dialux-bridge"))
sys.path.insert(0, str(ROOT / "src" / "geometry-engine"))
sys.path.insert(0, str(ROOT / "src" / "lighting-engine"))
sys.path.insert(0, str(ROOT / "src" / "mcp-server"))

TOOL = "dialux-ai"
TOOL_VERSION = "0.1.0"
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".gif"}


def _utf8_stdout() -> None:
    with contextlib.suppress(Exception):
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]


def _write_json(data: object, out: str | None) -> None:
    text = json.dumps(data, indent=2, ensure_ascii=False)
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(text, encoding="utf-8")
        print(f"wrote {out}")
    else:
        print(text)


def _collect_images(paths: list[str]) -> list[str]:
    images: list[str] = []
    for raw in paths:
        p = Path(raw).expanduser()
        if p.is_dir():
            for f in sorted(p.rglob("*")):
                if f.is_file() and f.suffix.lower() in IMAGE_SUFFIXES:
                    images.append(str(f))
        elif p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES:
            images.append(str(p))
    seen: set[str] = set()
    unique: list[str] = []
    for item in images:
        key = str(Path(item).resolve())
        if key not in seen:
            seen.add(key)
            unique.append(item)
    return unique


def _report_summary(report: dict) -> dict:
    rooms = report.get("rooms") or []
    checks = [c for r in rooms for c in (r.get("checks") or [])]
    return {
        "title": report.get("title"),
        "date": report.get("date"),
        "rooms": len(rooms),
        "luminaires": len(report.get("luminaires") or []),
        "checks_total": len(checks),
        "checks_passed": sum(1 for c in checks if c.get("passed")),
        "provenance": report.get("provenance"),
    }


def cmd_inspect(args) -> int:
    from dialux_project.evo_archive import EvoArchiveError, inspect_evo

    try:
        inventory = inspect_evo(args.evo).to_dict()
    except EvoArchiveError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _write_json(inventory, args.out)
    return 0


def cmd_extract(args) -> int:
    from dialux_project.evo_archive import EvoArchiveError, extract_readable

    try:
        manifest = extract_readable(args.evo, args.out)
    except EvoArchiveError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"extracted {manifest['entry_count']} readable entries -> {manifest['out_dir']}")
    return 0


def cmd_report(args) -> int:
    from dialux_project.report_pdf import DialuxReportError, parse_report_pdf

    try:
        report = parse_report_pdf(args.pdf)
    except DialuxReportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _write_json(report.to_dict(), args.out)
    return 0


def cmd_deck(args) -> int:
    from dialux_reporting import build_deck

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    images = _collect_images(args.images or [])
    out = build_deck(data, args.out, images)
    print(f"wrote {out} ({len(images)} images)")
    return 0


def cmd_capture(args) -> int:
    from dialux_project.evo_archive import EvoArchiveError, extract_readable, inspect_evo
    from dialux_project.report_pdf import DialuxReportError, parse_report_pdf
    from dialux_reporting import build_deck

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    evo_dir = out_dir / "evo"
    try:
        inventory = inspect_evo(args.evo)
        extract_manifest = extract_readable(args.evo, evo_dir)
        report = parse_report_pdf(args.pdf)
    except (EvoArchiveError, DialuxReportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    report_dict = report.to_dict()
    data_path = out_dir / "data.json"
    data_path.write_text(json.dumps(report_dict, indent=2, ensure_ascii=False), encoding="utf-8")
    images = _collect_images([str(evo_dir)])
    deck_path = build_deck(report_dict, out_dir / "deck.html", images)

    manifest = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "inputs": {
            "evo": {
                "path": str(Path(args.evo).resolve()),
                "sha256": inventory.file.sha256,
                "size_bytes": inventory.file.size_bytes,
                "archive_version": inventory.info.version if inventory.info else None,
                "result_groups": inventory.result_groups,
            },
            "pdf": {
                "path": str(Path(args.pdf).resolve()),
                "sha256": report.source_sha256,
                "page_count": report.page_count,
            },
        },
        "report": _report_summary(report_dict),
        "extract": {
            "out_dir": extract_manifest["out_dir"],
            "entry_count": extract_manifest["entry_count"],
        },
        "outputs": {
            "data_json": str(data_path),
            "deck_html": str(deck_path),
            "images": len(images),
        },
    }
    manifest_path = out_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"capture complete -> {out_dir}")
    print(f"  data:   {data_path.name}")
    print(f"  deck:   {deck_path.name}")
    print(
        f"  report: {manifest['report']['rooms']} room(s), "
        f"{manifest['report']['luminaires']} luminaire type(s), "
        f"{manifest['report']['checks_passed']}/{manifest['report']['checks_total']} checks passed"
    )
    return 0


def cmd_ui(args) -> int:
    from dialux_uia import UiaError, run_action

    try:
        result = run_action(
            args.action,
            mode=args.mode,
            evo=args.evo,
            work_dir=args.work_dir,
            allow_original=args.allow_original,
            timeout_s=args.timeout,
        )
    except UiaError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _write_json(result, args.out)
    return 0 if result.get("ok") else 1


def _detect_snapshot() -> dict:
    from dialux_probe.process import detect_dialux

    processes = detect_dialux()
    items = [p.to_dict() for p in processes]
    return {"running": len(items) > 0, "process_count": len(items), "processes": items}


def _tool_catalog() -> list[dict]:
    return [
        {
            "name": "dialux_detect_installation",
            "type": "read",
            "status": "implemented",
            "command": "detect",
            "notes": "Local install/process probe via PowerShell + registry/filesystem",
        },
        {
            "name": "dialux_get_status",
            "type": "read",
            "status": "implemented",
            "command": "ui --action status",
            "notes": "Live DIALux UI/process status (Windows interactive session required)",
        },
        {
            "name": "dialux_list_capabilities",
            "type": "read",
            "status": "implemented",
            "command": "tools",
            "notes": "Truthful local capability listing",
        },
        {
            "name": "dialux_inspect_project",
            "type": "read",
            "status": "implemented",
            "command": "inspect|summary",
            "notes": "Container-level EVO inspection + native PDF report parse",
        },
        {
            "name": "dialux_evo_version",
            "type": "read",
            "status": "partial",
            "command": "ui --action version",
            "notes": "Running executable version; a match does not enable native writes",
        },
        {
            "name": "bim_inspect_ifc_materials",
            "type": "read",
            "status": "implemented",
            "command": "call bim_inspect_ifc_materials",
            "notes": "Read-only IFC material associations and reflectance property inspection",
        },
        {
            "name": "bim_propose_material_plan",
            "type": "read",
            "status": "implemented",
            "command": "call bim_propose_material_plan",
            "notes": "Approval-only reflectance plan; no IFC or DIALux changes",
        },
        {
            "name": "catalog_load_local",
            "type": "read",
            "status": "implemented",
            "command": "catalog <path>",
            "notes": "Loads user-supplied local LDT/IES photometry; no downloads or redistribution",
        },
        {
            "name": "design_propose_layout",
            "type": "read",
            "status": "implemented",
            "command": "propose <width> <length>",
            "notes": "Interior/exterior placement proposal (external-proposal, no DIALux writes)",
        },
        {
            "name": "design_parse_requirements",
            "type": "read",
            "status": "implemented",
            "command": "call design_parse_requirements",
            "notes": "Validates tagged {normative|project-target|advisory} requirements",
        },
        {
            "name": "dialux_get_audit_log",
            "type": "read",
            "status": "planned",
            "command": None,
            "notes": "No MCP audit log store yet",
        },
        {
            "name": "dialux_open_project",
            "type": "write-lite",
            "status": "implemented",
            "command": "ui --action open-copy --evo <file>",
            "notes": "Opens a working copy only; refuses live DIALux\\Projects unless overridden",
        },
        {
            "name": "dialux_backup_project",
            "type": "write",
            "status": "partial",
            "command": "capture/extract/open-copy",
            "notes": "Copy/manifest workflows exist; no formal backup/restore command yet",
        },
        {
            "name": "dialux_restore_backup",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "Not implemented",
        },
        {
            "name": "dialux_create_project",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "No verified safe write path",
        },
        {
            "name": "dialux_create_room",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "No verified safe write path",
        },
        {
            "name": "dialux_modify_room",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "No verified safe write path",
        },
        {
            "name": "dialux_place_luminaires",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "No verified safe write path",
        },
        {
            "name": "dialux_configure_luminaire",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "No verified safe write path",
        },
        {
            "name": "dialux_configure_calculation",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "No verified safe write path",
        },
        {
            "name": "dialux_run_calculation",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "No verified safe control path",
        },
        {
            "name": "dialux_get_results",
            "type": "read",
            "status": "implemented",
            "command": "report|capture",
            "notes": "Reads native DIALux PDF report (provenance-tagged)",
        },
        {
            "name": "design_parse_requirements",
            "type": "read",
            "status": "planned",
            "command": None,
            "notes": "Not implemented",
        },
        {
            "name": "design_propose_layout",
            "type": "read",
            "status": "planned",
            "command": None,
            "notes": "Not implemented",
        },
        {
            "name": "design_apply_proposal",
            "type": "write",
            "status": "planned",
            "command": None,
            "notes": "Not implemented",
        },
        {
            "name": "qa_run_checks",
            "type": "read",
            "status": "planned",
            "command": None,
            "notes": "Report contains pass/fail checks; standalone QA tool not implemented",
        },
        {
            "name": "report_export",
            "type": "write-lite",
            "status": "implemented",
            "command": "deck|capture",
            "notes": "Generates local HTML deck/manifest from parsed native report",
        },
        {
            "name": "project_export",
            "type": "write-lite",
            "status": "partial",
            "command": "extract|capture",
            "notes": "Exports readable EVO artifacts/manifest; not a DIALux-native project export",
        },
    ]


def cmd_detect(args) -> int:
    try:
        data = _detect_snapshot()
    except Exception as exc:  # pragma: no cover - defensive
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _write_json(data, args.out)
    return 0


def cmd_summary(args) -> int:
    from dialux_project.evo_archive import EvoArchiveError, inspect_evo
    from dialux_project.report_pdf import DialuxReportError, parse_report_pdf

    try:
        inventory = inspect_evo(args.evo)
        report = parse_report_pdf(args.pdf)
    except (EvoArchiveError, DialuxReportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    summary = {
        "evo": {
            "path": str(Path(args.evo).resolve()),
            "sha256": inventory.file.sha256,
            "archive_version": inventory.info.version if inventory.info else None,
            "title": inventory.info.title if inventory.info else None,
            "result_groups": inventory.result_groups,
            "entry_count": inventory.entry_count,
        },
        "report": _report_summary(report.to_dict()),
        "rooms": [room.__dict__ for room in report.rooms],
        "luminaires": [lum.__dict__ for lum in report.luminaires],
    }
    _write_json(summary, args.out)
    return 0


def cmd_tools(args) -> int:
    data = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "capabilities": _tool_catalog(),
    }
    _write_json(data, args.out)
    return 0


def cmd_catalog(args) -> int:
    from dialux_lighting import CatalogError, load_catalog

    try:
        catalog = load_catalog(args.path, max_files=args.max_files)
    except (CatalogError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _write_json(catalog.to_dict(), args.out)
    return 0


def cmd_propose(args) -> int:
    from dialux_lighting import Area, LayoutError, propose_layout

    try:
        area = Area(
            width_m=args.width,
            length_m=args.length,
            name=args.name,
            surface=args.surface,
        )
        proposal = propose_layout(
            area,
            strategy=args.strategy,
            spacing_m=args.spacing,
            mounting_height_m=args.height,
            margin_m=args.margin,
        )
    except (LayoutError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    _write_json(proposal.to_dict(), args.out)
    return 0


def cmd_call(args) -> int:
    from dialux_mcp import dispatch

    raw = args.arguments
    if args.arguments_file:
        raw = Path(args.arguments_file).read_text(encoding="utf-8-sig")
    try:
        arguments = json.loads(raw) if raw else {}
    except json.JSONDecodeError as exc:
        print(f"error: invalid JSON arguments: {exc}", file=sys.stderr)
        return 2
    result = dispatch(args.name, arguments)
    _write_json(result, args.out)
    return 0 if result.get("ok") else 1


def cmd_status(args) -> int:
    from dialux_uia import UiaError, run_action

    result: dict[str, object] = {"tool": TOOL, "tool_version": TOOL_VERSION}
    try:
        result["detection"] = _detect_snapshot()
    except Exception as exc:  # pragma: no cover - defensive
        result["detection_error"] = str(exc)
    if args.ui:
        try:
            result["ui"] = run_action("status", timeout_s=args.timeout)
        except UiaError as exc:
            result["ui_error"] = str(exc)
    _write_json(result, args.out)
    return 0


def cmd_doctor(args) -> int:
    checks: dict[str, object] = {
        "tool": TOOL,
        "tool_version": TOOL_VERSION,
        "python": sys.version,
        "platform": sys.platform,
    }
    for module in ("pypdf", "jinja2"):
        try:
            __import__(module)
            checks[module] = True
        except ImportError:
            checks[module] = False
    checks["ui_script"] = (ROOT / "scripts" / "dialux_ui.ps1").is_file()
    checks["windows"] = sys.platform == "win32"
    try:
        checks["dialux_detection"] = _detect_snapshot()
    except Exception as exc:  # pragma: no cover - defensive
        checks["dialux_detection_error"] = str(exc)
    checks["capabilities"] = _tool_catalog()
    _write_json(checks, args.out)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog=TOOL, description="DIALux AI Studio CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("inspect", help="inventory an .evo container")
    p.add_argument("evo")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("extract", help="extract readable .evo entries")
    p.add_argument("evo")
    p.add_argument("-o", "--out", required=True)
    p.set_defaults(func=cmd_extract)

    p = sub.add_parser("report", help="parse a DIALux PDF report")
    p.add_argument("pdf")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("summary", help="summarize .evo + native DIALux PDF report")
    p.add_argument("evo")
    p.add_argument("pdf")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_summary)

    p = sub.add_parser("deck", help="build an HTML deck from report JSON")
    p.add_argument("data")
    p.add_argument("-o", "--out", required=True)
    p.add_argument("--images", nargs="*", default=[])
    p.set_defaults(func=cmd_deck)

    p = sub.add_parser("capture", help=".evo + PDF -> data.json + deck.html + manifest")
    p.add_argument("evo")
    p.add_argument("pdf")
    p.add_argument("-o", "--out", required=True)
    p.set_defaults(func=cmd_capture)

    p = sub.add_parser("detect", help="detect local DIALux installation/process")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_detect)

    p = sub.add_parser("ui", help="allow-listed UI Automation action")
    p.add_argument(
        "--action",
        required=True,
        choices=["status", "version", "modes", "dump", "select-mode", "open-copy"],
    )
    p.add_argument("--mode")
    p.add_argument("--evo")
    p.add_argument("--work-dir")
    p.add_argument("--allow-original", action="store_true")
    p.add_argument("--timeout", type=float, default=120.0)
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_ui)

    p = sub.add_parser("doctor", help="environment readiness")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("catalog", help="load user-supplied local LDT/IES photometry files")
    p.add_argument("path")
    p.add_argument("--max-files", type=int, default=500)
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_catalog)

    p = sub.add_parser("propose", help="create an interior/exterior luminaire placement proposal")
    p.add_argument("width", type=float)
    p.add_argument("length", type=float)
    p.add_argument("--name", default="Area")
    p.add_argument("--surface", choices=["interior", "exterior"], default="interior")
    p.add_argument("--strategy", choices=["grid", "perimeter", "exterior_street"], default="grid")
    p.add_argument("--spacing", type=float, default=3.0)
    p.add_argument("--height", type=float, default=3.0)
    p.add_argument("--margin", type=float, default=None)
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_propose)

    p = sub.add_parser("call", help="dispatch a registered MCP-style tool by name")
    p.add_argument("name")
    p.add_argument("--arguments", help="JSON object of tool arguments")
    p.add_argument("--arguments-file", help="path to a JSON file of tool arguments")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_call)

    p = sub.add_parser("tools", help="list available CLI/MCP tool capabilities")
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_tools)

    p = sub.add_parser("status", help="combined detection status (+ optional live UI status)")
    p.add_argument("--ui", action="store_true", help="also query live DIALux UI status")
    p.add_argument("--timeout", type=float, default=120.0)
    p.add_argument("-o", "--out")
    p.set_defaults(func=cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
