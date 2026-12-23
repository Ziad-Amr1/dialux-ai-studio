# DIALux AI Studio

AI automation and MCP integration layer for **DIALux evo** â€” *pre-alpha, documentation & feasibility phase.*

> **Honest status:** nothing in this repository automates DIALux yet. No capability is verified at runtime.
> See [`docs/TECHNICAL_FEASIBILITY_AUDIT.md`](docs/TECHNICAL_FEASIBILITY_AUDIT.md) for what is known.

## Target
Python MCP server â‡„ C#/.NET 8 DIALux bridge â‡„ DIALux evo, with geometry, lighting, QA and evidence engines.
Native DIALux calculations only.

## Layout
`docs/` documentation & ADRs Â· `src/` components (placeholders only) Â· `tests/` Â· `scripts/` Â· `research/experimental/` isolated RE code Â·
`logs/`, `artifacts/` (git-ignored output).

## Start here
1. [Roadmap](docs/IMPLEMENTATION_ROADMAP.md) 2. [Architecture](docs/SYSTEM_ARCHITECTURE.md) 3. [Feasibility audit](docs/TECHNICAL_FEASIBILITY_AUDIT.md)

## Reproduce the environment audit (read-only)
```powershell
powershell -NoProfile -File scripts/inspect_dialux_install.ps1
powershell -NoProfile -File scripts/validate_repo.ps1
```

## License
MIT ? see [LICENSE](LICENSE). Note: this license covers original code in this repo; DIALux/DIAL and their assets remain property of their respective owners.
