# Implementation Roadmap

Each phase has **exit criteria** that must be demonstrated by a reproducible test or recorded evidence
(see `TESTING_STRATEGY.md`). A feature is not "done" until its capability row in
`TECHNICAL_FEASIBILITY_AUDIT.md` moves to *verified*.

Current position: **Phase 0 complete; Phase 1 static investigation complete (2026-12-13), experiments E-002..E-007 awaiting user-made disposable project; Phase 2 not started.**

## Phase 0 — Repository & environment ✅ (this commit)
- Git repo, directory layout, `.gitignore/.gitattributes/.editorconfig`, `pyproject.toml` (ruff/pytest config), CI skeleton, docs, ADR-0001/0002.
- Exit: `git status` clean; `scripts/validate_repo.ps1` passes.
- Not done: .NET solution (created in Phase 2 once the bridge approach is chosen); virtualenv.

## Phase 1 — Feasibility & investigation (static part ✅ done 2026-12-13; experiments pending)
Done (see `docs/reports/`): licence review, open-source review (read-only), local ecosystem review, static interchange/.NET/UIA analysis, strategy comparison, ADR-0002/0003.
Remaining, all non-destructive, on user-made disposable projects (user action needed; see docs/OWNER_RUN_EXPERIMENTS_E002_E003.md):
- **E-002** UIA tree dump of a running DIALux (`scripts/uia_dump.ps1`, read-only) — proves detection, window/menu discovery, AutomationId availability.
- **E-003** Launch via file association / `DIALux_x64.exe "<copy>.evo"`; record dialogs, timing, window title/dirty flag.
- **E-004** STF save → load round-trip (no format spec assumed; record what survives).
- **E-005** IFC export/import round-trip.
- **E-006** Calculation + report export: catalogue formats (PDF, Excel/CSV/XML?) and which numbers they carry.
- **E-007** CAD (DXF) export contents.
- **L-1** Send the six licensing questions to DIAL (owner decision) — **Gate G-LEGAL** stays closed until answered.
- **L-2** Confirm ownership/licence of reuse candidates (owner).
Exit: every capability row has evidence-backed status; Feasibility audit v3; review of Phase 1 by the owner. **Phase 2 does not start before this review.**

## Phase 2 — Bridge prototype (starts after Phase 1 review)
- `src/dialux-bridge/` .NET 8 (`net8.0-windows`), BCL-only Core (permissions, tool/status/error contract, pipe framing, endpoint-ownership guard) modelled on `revit-ai-agent` Core **once its licence is confirmed**, otherwise re-implemented from the documented pattern.
- Backends: `FileExchangeBackend` (A: workspace, copy/backup, STF/IFC/DXF read, export collection), `UiAutomationBackend` (B: detect, attach, window/menu map, open/import/export, read-back verification). **No native backend.**
- Per-build UI maps (`ui-maps/5.14.1.2.json`) and capability flags; English UI first.
- Exit: integration test on a synthetic fixture: launch → open copy → read title/state → import STF → verify room count → export → collect file.
## Phase 3 — MCP server foundation
- `src/mcp-server/` Python, installed `mcp` SDK + `pydantic` (no new dependencies), stdio; skeleton adapted from `rhino` MCP server **without** any code-execution endpoint; `path_security` confinement adapted from `RevitAI_Studio` (MIT, attribution).
- Read-only tools first; approval-token mechanism designed here (operation-hash bound, single use).
- Exit: tested with an MCP client; unit tests with a fake bridge.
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

## Experiment results 2026-12-13
First real-project run: process detection and .evo container validation implemented and tested; UI experiments E-007..E-010 **blocked by desktop isolation** (see docs/reports/FIRST_REAL_PROJECT_EXPERIMENT.md). New top task: **T-0 obtain interactive-desktop access** (user-run scripts or a shared-desktop harness).

## Prioritized next steps (post-Phase-1 review)
1. **Owner:** create disposable `scratch_phase1.evo`; run **E-002** (UIA dump) and **E-003**.
2. **Owner:** decide whether to send licensing questions to DIAL (L-1); approve/deny sandboxed deeper reading of third-party sources.
3. **Owner:** confirm sibling-repo licences/ownership (L-2).
4. **E-004/E-005/E-006**: round-trips and report-format catalogue → decides how results will be extracted.
5. Review Phase 1 → freeze ADR-0002 → start Phase 2 (A+B backends).
6. Phase 3 can begin in parallel with fake-bridge unit tests once the tool contract is stable (no DIALux needed).

## Reuse tasks from local ecosystem review
- R-1 permission/status/error contract ← `revit-ai-agent` Core (licence pending)
- R-2 path confinement ← `RevitAI_Studio` `path_security.py` (MIT)
- R-3 MCP server skeleton ← `rhino` (MIT; drop `exec`)
- R-4 solver-wrapper + result-parse + standards benchmark pattern ← `isimpa-ai-mcp` (MIT)
- Each adoption logged via ADR note (origin, commit, path, licence).

## Resolved decisions to date
- Python MCP server + C# bridge split (brief).
- Bridge strategy: Hybrid A+B, C gated (ADR-0002).
- Legal gate and reuse policy (ADR-0003).
- Repository licence **undecided** (ADR-0001).

## Four-stage workflow progress update — based on main `871a1ca2fec460e0e9a1a7cad815304bcf3423d1`

This update records the implemented repository work without rewriting the earlier historical phase plan.

| Stage | Implemented in the current feature branch | Remaining acceptance gate |
|---|---|---|
| 1. Native UI control | Added `dialux_select_tool` plus `dialux_invoke_tool_action`: exact allow-listed tool/action pairs, unique enabled TabItem, selected-state check, unique enabled descendant Button and exact build/path checks. | Owner-run on a disposable copy: arm a Space or LuminaireArrangement command, perform a small viewport gesture manually, and verify the new object in Project Tree. The agent still does not generate viewport coordinates or perform the gesture. Added `dialux_inspect_project_tree` to read visible nodes after the owner completes the gesture; filters/collapsed groups must be accounted for. |
| 2. Facade design workflow | Added `design_propose_facade_layout`: explicit facade row positions/aim points plus external vertical illuminance evaluation using user-supplied Type-C IES photometry. | Validate against real vendor asymmetric IES files and facade orientation/C0 conventions. No fixture is inserted into the DIALux model. |
| 3. Native calculation | Hardened `dialux_run_calculation`: opt-in, exact executable build, one process, exact active document path inside the workspace working-copies folder, unique enabled Calculate button, bounded button lifecycle observation. | Owner-run test on a disposable copy; confirm actual calculation completion, export a native PDF, parse and validate native values. Button state alone is not completion evidence. |
| 4. Iteration | Added `design_optimize_facade`: bounded coordinate search over aim points against external average illuminance, U0 and hotspot targets. | Validate external results against a native DIALux calculation/report. A native calculate → native result read-back → native scene update loop is not implemented. |

### Explicitly out of scope until verified

- Completing native Space/geometry/luminaire creation after the draw command has been armed; viewport gesture and object read-back remain manual.
- Native luminaire rotation/aiming and calculation-surface configuration.
- Automatic PDF save and IFC export. The OutputTree report preview can now be rendered and checked, but saving remains manual.
- Automatic IFC wizard completion. evo 14.1 supports multi-IFC import with shared coordinates; the step-specific dialog controls still need owner UIA evidence.
- Automatic retry/optimization against native DIALux results.

These remain blocked because the supplied UIA evidence exposes the tool panels but does not provide a verified geometry interaction surface or post-action object read-back. Do not replace these gates with guessed screen coordinates or generic clicks.


### Additional native UI bridge increment — owner-evidence based

Added `dialux_invoke_tool_action` using only exact pairs observed in the owner-provided evo 14.1 UIA captures:
- SpaceTool: rectangle, circle and polygon contour commands.
- LuminaireArrangementTool: rectangle, polygon, circle, line and individual point commands.
- OutputTreeTool: native report render command.

Every action requires the local `DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1` opt-in, exact build `5.14.1.2`, exactly one DIALux process, the active project path under `DIALUX_AI_WORKSPACE/working-copies`, a selected parent tab and a unique enabled descendant button. The action is not a generic clicker. Native draw commands only arm DIALux's tool mode; a human viewport gesture and native object read-back are still acceptance gates. Report rendering checks the viewer and Print button but does not save a PDF.


### Native read-back increment

Added `dialux_inspect_project_tree`, a read-only UIA query that requires the selected `ProjectTreeTool` and returns currently visible list items plus expansion and filter indicators. This can provide evidence that a user-completed Space/luminaire viewport gesture created a visible native item. It intentionally does not claim completeness for collapsed or filtered trees and does not return trustworthy 3D coordinates.

The calculation watcher now observes both `CommonCalculationButton.IsEnabled` and the child `CalculationCommandText` value. DIALux documents that this button changes to “Cancel calculation” during calculation. The watcher records a bounded start/idle cycle but continues to emit `completion_verified=false`; the native result report remains the source of result read-back.


### IFC import wizard discovery

Added `dialux_inspect_import_menu` to expand File > Import and list the visible menu items without selecting one. This captures the real import format IDs for the installed evo 14.1 UI. The IFC wizard still needs focused captures of its file-selection step, import method/reflectance step and Finish button. The final Finish/commit action remains gated until all preconditions and post-import tree/object read-back can be verified.


### Native read-only verification tools

Added three read-only discovery/verification helpers to bridge the gap between armed UI commands and native project evidence:
- `dialux_inspect_project_tree`: visible node snapshot with filter/collapse warnings, useful after manual placement.
- `dialux_inspect_active_luminaire`: reads active/catalog luminaire identity and technical fields, without claiming scene insertion.
- `dialux_inspect_import_menu`: lists visible File > Import options to guide the next IFC wizard mapping step.

The native calculation watcher now also records the documented `CalculationCommandText` transition to “Cancel calculation” while active. It remains a lifecycle signal only; a native report/result read-back is still required.


### Native report export discovery

Added `dialux_inspect_report_save_menu`, which validates the OutputTree report viewer and Print button and expands the captured `MenuSaveAs` / `Save as...` menu to enumerate visible export formats. It does not select an option, open a save dialog or create a file. To finish PDF export, capture the actual format list and save-dialog controls on a disposable copy, then implement a path-confined save/read-back step with unique control validation.
