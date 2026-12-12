# Implementation Roadmap

Each phase has **exit criteria** that must be demonstrated by a reproducible test or recorded evidence
(see `TESTING_STRATEGY.md`). A feature is not "done" until its capability row in
`TECHNICAL_FEASIBILITY_AUDIT.md` moves to *verified*.

Current position: **Phase 0 complete (this commit); Phase 1 partially done (static audit).**

## Phase 0 — Repository & environment ✅ (this commit)
- Git repo, directory layout, `.gitignore/.gitattributes/.editorconfig`, `pyproject.toml` (ruff/pytest config), CI skeleton, docs, ADR-0001/0002.
- Exit: `git status` clean; `scripts/validate_repo.ps1` passes.
- Not done: .NET solution (created in Phase 2 once the bridge approach is chosen); virtualenv.

## Phase 1 — Feasibility & reverse engineering (partially done)
Done: install inventory, assembly inventory (static), toolchain report.
Remaining (all non-destructive, on disposable copies):
1. 1.1 Read-only audit of open-source references (clone to scratch dir, no execution).
2. 1.2 Read the EULA/licence terms; record in ADR; decide legal envelope.
3. 1.3 Create a *new empty* project manually in the UI, save it, inspect file container format (zip? XML?). Store only synthetic fixtures.
4. 1.4 Launch DIALux via script; record whether file argument opens a project; detect window/process; record startup dialogs.
5. 1.5 UI Automation tree dump (read-only) to assess AutomationIds.
6. 1.6 Catalogue export formats (reports, IFC, DXF) on a synthetic room.
7. 1.7 Test STF import with a hand-written minimal STF.
8. 1.8 Metadata-only (System.Reflection.Metadata / MetadataLoadContext) dump of interface members → `docs/reports/`.
- Exit: every capability row has evidence-backed status; Feasibility report v2; ADR-0002 finalised.

## Phase 2 — Native bridge prototype
- `src/dialux-bridge/` .NET 8 solution (`net8.0-windows`), JSON-RPC (stdio or named pipe) contract with versioned schema.
- Commands: `detect`, `version`, `launch`, `attach`, `list_open_projects`, `open_project(copy)`, `inspect_project` (as far as Phase 1 permits).
- Structured error taxonomy; state-change verification (re-read after action).
- Exit: integration test passes against installed build on a synthetic fixture.

## Phase 3 — MCP server foundation
- `src/mcp-server/` Python, official MCP SDK; stdio transport.
- Read-only tools first (`dialux_detect_installation`, `dialux_get_status`, `dialux_inspect_project`…), pydantic schemas, request IDs, structured JSON logging to `logs/`.
- Exit: tested with an MCP client (MCP Inspector + one agent client); unit tests with a fake bridge.

## Phase 4 — Project creation & modification
- Mandatory pre-write backup, approval gate, dry-run diff, post-write verification.
- Geometry via the verified path (IFC/DXF/STF import or API); luminaire insertion/config.
- Exit: round-trip test: generate room → import → inspect → compare to input within tolerance.

## Phase 5 — Native calculations
- Trigger native calculation, wait with timeout/progress, read results (illuminance, uniformity, UGR if offered) from a native source.
- Result provenance (`source=native`), cross-check against values shown in DIALux UI for fixtures.
- Exit: calculation evidence package for ≥3 fixtures, failures/incomplete states handled.

## Phase 6 — AI lighting design workflows
- Requirement schema (room type, target Em, U0, UGR, standard reference — separated into *normative / project target / advisory*).
- Proposal generator (layout strategies), approval, execute, inspect, iterate with bounded iteration count.
- Exit: scripted scenario reaches targets using native results only.

## Phase 7 — QA & deliverables
- QA engine rules, structured QA reports, evidence bundle (before/after, logs, screenshots, exports), regression suite.
- Exit: end-to-end regression on fixtures in CI-or-local-runner.

## Phase 8 — Production readiness
- Compatibility matrix + runtime gate, hardening, installer/packaging, docs, recovery/rollback drills, licence finalisation.

## Prioritized next steps (immediate)
1. **Create a disposable test project** (manual, synthetic; not committed with proprietary data) — unblocks 1.3–1.7.
2. **Read EULA** (1.2) before any in-process experiment.
3. **Dump UIA tree + launch behaviour** (1.4, 1.5): decides fallback viability cheaply.
4. **Audit the two open-source references** read-only (1.1).
5. **STF minimal import experiment** (1.7): cheapest route to geometry+luminaires if supported.
6. **Metadata dump** of interface assemblies (1.8).
7. Only then pick ADR-0002 option and start Phase 2.

## Resolved decisions to date
- Python MCP server + C# bridge split (given by project brief); bridge mechanism **undecided** (ADR-0002).
- Licence **undecided** (ADR-0001).
