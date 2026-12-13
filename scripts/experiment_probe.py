"""Run the verified read-only probes and write a structured JSON log.

Usage:  python scripts/experiment_probe.py --evo <path-to-copy.evo> --out <log.json>

Only read-only operations: process detection and .evo container inventory.
Refuses to inspect the DIALux Projects folder's original file unless --allow-original is given
(experiments must use working copies).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "project-engine"))
sys.path.insert(0, str(ROOT / "src" / "dialux-bridge"))

from dialux_probe.process import detect_dialux  # noqa: E402

from dialux_project.evo_archive import inspect_evo  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--allow-original", action="store_true")
    args = ap.parse_args()

    evo = Path(args.evo).resolve()
    if "DIALux\\Projects" in str(evo) and not args.allow_original:
        print("refusing: use a working copy, not the original project", file=sys.stderr)
        return 2

    record = {
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "processes": [p.to_dict() for p in detect_dialux()],
        "evo": inspect_evo(evo).to_dict(),
    }
    Path(args.out).write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
