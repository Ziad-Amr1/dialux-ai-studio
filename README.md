# DIALux AI Studio

AI automation and MCP integration layer for **DIALux evo** â€” *pre-alpha, documentation & feasibility phase.*

> **Honest status:** nothing in this repository automates DIALux yet. No capability is verified at runtime.
> See [`docs/TECHNICAL_FEASIBILITY_AUDIT.md`](docs/TECHNICAL_FEASIBILITY_AUDIT.md) for what is known.

## Target
Python MCP server + C#/.NET 8 DIALux bridge + DIALux evo, with geometry, lighting, QA and evidence engines.
Native DIALux calculations only.

## Layout
`docs/` documentation & ADRs · `src/` components · `tests/` · `scripts/` · `research/experimental/` isolated RE code ·
`logs/`, `artifacts/` (git-ignored output).

## Start here
1. [Roadmap](docs/IMPLEMENTATION_ROADMAP.md) 2. [Architecture](docs/SYSTEM_ARCHITECTURE.md) 3. [Feasibility audit](docs/TECHNICAL_FEASIBILITY_AUDIT.md)

## CLI (implemented read-only tools)
```powershell
python scripts/dialux_ai.py doctor                  # environment + DIALux detection + capabilities
python scripts/dialux_ai.py tools                   # list tool/status map
python scripts/dialux_ai.py detect                  # local DIALux install/process probe
python scripts/dialux_ai.py inspect project.evo     # .evo container inventory (JSON)
python scripts/dialux_ai.py report light.pdf        # parse native DIALux PDF report
python scripts/dialux_ai.py summary project.evo light.pdf
python scripts/dialux_ai.py capture project.evo light.pdf -o artifacts/run1
python scripts/dialux_ai.py catalog ./my_photometry # load local .ldt/.ies (no downloads)
python scripts/dialux_ai.py propose 10 8 --surface exterior --strategy exterior_street
python scripts/dialux_ai.py call design_propose_layout --arguments-file args.json
python scripts/dialux_ai.py ui --action status      # Windows interactive desktop only
```

Lighting-engine scope: local photometry catalog, tagged requirements, and interior/exterior
placement **proposals** only (`external-proposal`). DIALux writes and catalog downloads are
gated/out of scope (ADR-0002/0003); results are never presented as native DIALux calculations.

## Reproduce the environment audit (read-only)
```powershell
powershell -NoProfile -File scripts/inspect_dialux_install.ps1
powershell -NoProfile -File scripts/validate_repo.ps1
```

## License
MIT ? see [LICENSE](LICENSE). Note: this license covers original code in this repo; DIALux/DIAL and their assets remain property of their respective owners.
