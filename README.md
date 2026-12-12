# DIALux AI Studio

AI automation and MCP integration layer for **DIALux evo** — *pre-alpha, documentation & feasibility phase.*

> **Honest status:** nothing in this repository automates DIALux yet. No capability is verified at runtime.
> See [`docs/TECHNICAL_FEASIBILITY_AUDIT.md`](docs/TECHNICAL_FEASIBILITY_AUDIT.md) for what is known.

## Target
Python MCP server ⇄ C#/.NET 8 DIALux bridge ⇄ DIALux evo, with geometry, lighting, QA and evidence engines.
Native DIALux calculations only.

## Layout
`docs/` documentation & ADRs · `src/` components (placeholders only) · `tests/` · `scripts/` · `research/experimental/` isolated RE code ·
`logs/`, `artifacts/` (git-ignored output).

## Start here
1. [Roadmap](docs/IMPLEMENTATION_ROADMAP.md) 2. [Architecture](docs/SYSTEM_ARCHITECTURE.md) 3. [Feasibility audit](docs/TECHNICAL_FEASIBILITY_AUDIT.md)

## Reproduce the environment audit (read-only)
```powershell
powershell -NoProfile -File scripts/inspect_dialux_install.ps1
powershell -NoProfile -File scripts/validate_repo.ps1
```

## Licence
Undecided — see [ADR-0001](docs/DECISIONS/0001-licence-undecided.md).
