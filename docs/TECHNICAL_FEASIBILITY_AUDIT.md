# Technical Feasibility Audit

**Status:** Phase 1 – *partial, static only*. Date: 2026-12-12.
**Method:** read-only filesystem/registry inspection + raw-byte string scanning of assemblies
(no DIALux launch, no assembly loading, no project opened). Reproduce with
`scripts/inspect_dialux_install.ps1`; raw output: `docs/reports/install_inventory_2026-12-12.md`.

Verification vocabulary used everywhere in this repo:

| Status | Meaning |
|---|---|
| **VERIFIED-STATIC** | Observed on disk/registry in this audit. Says nothing about runtime behaviour. |
| **UNVERIFIED** | Suggested by evidence or third-party claims, no reproducible test yet. |
| **UNSUPPORTED** | Evidence says it is not offered. |
| **PLANNED** | Intended; nothing implemented. |

*Nothing in this project is currently "verified working" at runtime.*

## 1. Environment facts (VERIFIED-STATIC)

| Item | Finding |
|---|---|
| DIALux product | "DIALux evo (x64)", registry DisplayVersion / exe FileVersion **5.14.1.2** |
| Install dir | `C:\Program Files\DIAL GmbH\DIALux` (executables: `DIALux.exe`, `DIALux_x64.exe`, `DIALuxLayoutEditor.exe`, `ServiceTool.exe`, `Dialux.Feedback.exe`, `Dial.Logging.Process.exe`) |
| Runtime | .NET **8.0**, `Microsoft.NETCore.App` + `Microsoft.WindowsDesktop.App` (WPF) per `DIALux_x64.runtimeconfig.json` |
| Assemblies | 428 DLLs; 143 `Dialux.*`, 36 `Dial.*`; third-party: Stimulsoft, Xbim (IFC), NCalc, ScottPlot, ClosedXML, RestSharp, Newtonsoft.Json |
| Sibling components | `DIAL Communication Framework` (`DialComService.exe`) and `Data Dispatcher` in `C:\Program Files (x86)\DIAL GmbH`; **DIALux Bridge for Autodesk Revit 1.1.0** in `C:\ProgramData\DIAL` |
| Running now | DIALux not running |
| Mapping to marketing version ("evo 14", etc.) | **UNVERIFIED** – only the 5.14.1.2 build number is observed |

Toolchain (VERIFIED-STATIC): Git 2.56, Python 3.12.10, .NET SDKs 8.0.407 / 10.0.302 / 11.0.100,
.NET 8 runtimes (NETCore + WindowsDesktop) present → a net8.0 bridge can run in-process-compatible with DIALux.

## 2. Architectural observations (VERIFIED-STATIC, interpretation UNVERIFIED)

DIALux evo is a modular .NET 8 WPF application. Each module is split into `*.Interfaces.dll`
and implementation/`*.Factory.dll`, wired by a module manager (`Dialux.ModuleManager*`, `IModuleManager`,
`IConnectEvents`, `IDelayedInit` seen in strings). Relevant interface assemblies:

- **Project data:** `Dialux.ProjectData.Interfaces`, `ProjectData.Module.Interfaces`, `ProjectDataService.Interfaces` (`IBuilding`, `ILuminaireElement`, `ILightScene`, `ISpatialStructureElement`, `IObjectManager`… seen in strings).
- **Calculation / results:** `Dialux.InteractionResultsHandling.Interfaces` (`ISceneCalculationManager`, `IResultsManager`, `ICalculationSettings`, `ICalculationProgress`, `IBatchCalculationProgress`), `StreetLighting.CalculationManager*`, `EnergyPerformanceCalculator`, `NormData.*`.
- **Persistence / file handling:** `Dialux.Persistence*`, `InteractionFileHandling`, `InteractionProjectHandling`.
- **Import:** `ImportStf`, `ImportIfc` (+Xbim), `ImportDwg`, `ImportDlx4`, `ImportRasterGraphic`, `LuminaireDataImport`.
- **Export:** `Export.Interfaces` (`IIfcExport`, `IIfcExportConfiguration`), `Output.*` (reports, Stimulsoft).
- **Plugins:** `PluginTypes.Interfaces`, `Plugin.Module.Interfaces`: `IManufacturerPlugin`, `ILuminaireProductDataSource`, `IDaylightSystemProductDataSource`, `IStandardFurniturePlugin`, `IPlugInCommunicator`.

**Key interpretation:** the plugin interfaces observed are *manufacturer catalog/data-source* plugins, not a
documented project-automation API. The rich project/calculation interfaces are *internal*; DIAL does not
document them as supported. Using them would be reverse engineering of unsupported internals (version-fragile, see ADR-0002).

## 3. Capability matrix

Columns: Method = candidate integration method; Conf. = confidence that the method is *feasible*
(not that it works today).

| # | Capability | Evidence | Candidate method | Dependencies | Limitations | Conf. | Status |
|---|---|---|---|---|---|---|---|
| 1 | Detect install & version | Registry + exe FileVersion read | Registry/file inspection (Python or C#) | Windows | Version→marketing-name map unknown | High | VERIFIED-STATIC |
| 2 | Launch / detect running app | Exes present; no process running | `Process.Start` / process enumeration | Valid license/EULA acceptance | Not yet executed; startup dialogs unknown | Medium | UNVERIFIED |
| 3 | Open existing project | `InteractionProjectHandling`, `Persistence` assemblies; web claims `.evo` can be passed as arg | File arg / UI automation / internal API | Test copy of a project | Official CLI not documented; arg behaviour untested | Medium | UNVERIFIED |
| 4 | Create new project | Same modules | Internal API, UI automation, or import file (IFC/DWG/STF) → project | Import path must work | Unknown | Low–Med | UNVERIFIED |
| 5 | Inspect project objects | Interfaces exist (`IBuilding`, `ILightScene`…) | (a) in-process host loading internal interfaces; (b) parse saved project/exports (format unknown); (c) read results via export | Format/ABI knowledge | `.evo` file format undocumented here; internals unstable | Medium | UNVERIFIED |
| 6 | Create/modify rooms & geometry | Import modules (IFC/DWG/STF) + `GeometryFactory` | Generate IFC/DXF/STF → import; internal API; UI automation | Import fidelity | Generated geometry must be validated after import | Medium | UNVERIFIED |
| 7 | Insert/configure luminaires | `LuminaireDataImport`, `ILuminaireElement`, STF carries luminaire placements (per DIALux 4 convention) | STF import; internal API; UI automation | Photometric files (LDT/IES) – licensing of manufacturer data | evo STF support level unknown | Medium | UNVERIFIED |
| 8 | Run native calculation | `ISceneCalculationManager` etc. | Internal API in-process; UI automation (Calculate button) | Open project | Async/progress semantics unknown | Medium | UNVERIFIED |
| 9 | Read calculation results | `IResultsManager`, report/Output modules | Export report (PDF/Excel/…); internal API | Export formats to be catalogued | Output format stability | Medium | UNVERIFIED |
| 10 | Visualizations | Rendering/`Output` modules | UI export/screenshots | GPU, UI | Not tested | Low–Med | UNVERIFIED |
| 11 | Export reports/deliverables | `Output.*`, `Export.Ifc.Implementation`, ClosedXML, Stimulsoft | UI automation / internal API | – | Which formats evo exposes: to be catalogued | Medium | UNVERIFIED |
| 12 | Save safely | `Persistence*` | File copy backup + app save | Backups of copies | Untested | Medium | UNVERIFIED |
| 13 | STF import | `Dialux.ImportStf.dll` present locally | Import via UI / internal API | Sample STF | **Third-party web summaries claim evo dropped STF; local binary contradicts → resolve by experiment** | Medium | UNVERIFIED |
| 14 | IFC import/export | `ImportIfc`, `Export.Ifc.Implementation`, Xbim | UI / internal API; IFC library in Python (planned) | IFC sample | Fidelity unknown | Medium | UNVERIFIED |
| 15 | DXF/DWG import | `Dialux.ImportDwg*` | UI / API | Sample | Fidelity unknown | Medium | UNVERIFIED |
| 16 | Public CLI / scripting / COM | None found in install dir; web summaries say none | – | – | – | – | UNSUPPORTED (as far as observed; not exhaustively proven) |
| 17 | UI Automation fallback | WPF app → UIA tree normally available | `pywinauto` / `System.Windows.Automation` | Interactive desktop session | Slow, brittle, version-specific | Medium | UNVERIFIED |
| 18 | Revit Bridge as data path | Installed (v1.1.0); files not yet inspected | Study as reference for official exchange format | Revit | Likely Revit-only | Low | UNVERIFIED |

## 4. Open-source landscape (research references only)

Source: web search summaries on 2026-12-12; **repositories were not cloned, read, or run**. All claims below are UNVERIFIED.

| Project | Reported approach | Notes |
|---|---|---|
| `FaintGhost/go-dialux-mcp` | Go MCP server + isolated .NET host / session bridge into a dedicated evo process; no UI automation | Closest to ADR-0002 option B. Must be audited: injection technique, licensing implications, version coupling. |
| Python `dialux-mcp` variants | STF generation + `pywinauto` UI automation; tools like `health_check`, `run_calculation`, `export_report` | Closest to ADR-0002 option C. |

To do (Phase 1.1): clone read-only into an isolated directory, review license/security/code quality, record in `DIALUX_INTEGRATION_RESEARCH.md`. Do not copy code.

## 5. Licensing & distribution (UNRESOLVED)

- DIALux EULA not yet read; unknown whether in-process hosting/reflection into DIALux internals, or automated unattended use, is permitted.
- Redistributing DIAL assemblies is assumed **prohibited**; the bridge must reference installed assemblies at build/runtime from the user's own install, never vendor them.
- Manufacturer photometric data has separate licenses; fixtures must be synthetic or self-created.
- Project license of *this* repo: undecided (ADR-0001).

## 6. Risks

| ID | Risk | Impact | Mitigation |
|---|---|---|---|
| R1 | Internal APIs undocumented, change per release | Break on update | Version pinning, compatibility gate, thin adapter layer, prefer file-based paths |
| R2 | EULA forbids/limits automation or injection | Legal/distribution | Read EULA; contact DIAL; keep optional components separable |
| R3 | In-process hosting can corrupt user sessions/projects | Data loss | Work only on copies; backup; approval gates; dedicated evo process |
| R4 | UI automation brittle/locale dependent | Flaky | Last-resort; use stable AutomationIds if present; per-version test |
| R5 | Result extraction via PDF/screen is lossy | Wrong data | Prefer structured exports; cross-check against DIALux UI values |
| R6 | Geometry round-trip (IFC/DXF/STF → evo) loses info | Wrong models | Post-import inspection + golden fixtures |
| R7 | Accidentally presenting non-DIALux numbers as DIALux results | Integrity | Result provenance field `source: native|external`; no approximate engine labelled as DIALux |
| R8 | Single machine/desktop session dependency | CI limits | Separate hardware-free unit tests from `integration` marker |
| R9 | Third-party repos may be malicious/low quality | Security | Read-only review, never execute without sandbox |

## 7. Unresolved technical questions

1. Does `DIALux_x64.exe <file>` open a project, and with what flags (and `DIALux.exe` vs `_x64`)?
2. What is the `.evo` file format (zip/XML/binary)? Is it readable for inspection without DIALux?
3. Does the UI still expose STF import in this build? What STF dialect is accepted?
4. Which export formats does this build offer (PDF, Excel, XML, IFC, IES/LDT)? Are results machine-readable?
5. What are `DialComService` / `Data Dispatcher` for, and do they expose a local IPC endpoint (read-only check only; no probing of undocumented services without authorization)?
6. Does the Revit Bridge define a documented exchange schema?
7. Does the UI tree expose stable `AutomationId`s?
8. What does the EULA say regarding automation and reverse engineering?
9. How do the build number 5.14.1.2 and marketing releases map, and how frequently do builds change?

## 8. Conclusion

Full automation is **plausible but unproven**. The most defensible path, ordered by safety:
(1) file-exchange (IFC/DXF/STF) + UI automation + exported results; then, only after legal review and with
an isolated-process design, (2) a version-gated .NET bridge to internal interfaces. Detailed plan: `IMPLEMENTATION_ROADMAP.md`.

---

# Phase 1 Update (2026-12-13)

Supersedes parts of the Phase 0 text above where noted. Detailed evidence: `docs/reports/` (see `PHASE1_EXECUTIVE_SUMMARY.md`).

## Corrections to Phase 0
- §3 row 13 (STF): the UI resources contain "Load STF file" / "Save STF file" and an `_STF file...` menu item → **STF import and export are present in this build (VERIFIED-STATIC, UI strings)**. Web summaries claiming STF was dropped are wrong for this build. Content fidelity remains UNVERIFIED.
- §3 row 16: still no public CLI/API found; the `.evo` registry open-command (`DIALux.exe "%1"`) is the only file-argument evidence (registered, not tested).
- §5 Licensing: **resolved to evidence** — see `LICENSING_INVESTIGATION.md`. Key: §5(4) prohibits decompiling/RE/modification; automation and API use are not addressed.
- §4 open-source: now reviewed (README/tree/selected source, read-only) in `OPEN_SOURCE_MCP_REVIEW.md`; five projects, none verified by us.

## Updated capability matrix (changes only)
| # | Capability | New evidence | New status |
|---|---|---|---|
| 2 | Launch / detect | `.evo` open-command registered; `uia_dump.ps1` reports `NOT_RUNNING` correctly | detection script verified for absence; positive path BLOCKED (needs interactive session) |
| 3 | Open existing project | Registry shell command | UNVERIFIED (registered) |
| 13 | STF import **and export** | UI strings | present (static); fidelity UNVERIFIED |
| 14 | IFC import (wizard w/ content selection) and export | UI strings | present (static) |
| 15 | DWG/DXF | plan import and CAD export strings | present (static); DWG is an underlay |
| 17 | UI Automation | Third-party claim on 5.14.0.5; own tree not seen | UNVERIFIED (BLOCKED) |
| 8–9 | Native calculation / results | Calculation engine is a separate process `Dialux.ExtProcCalc.exe` (VERIFIED-STATIC); third parties claim native calc via in-process access on 5.14.1.2 | UNVERIFIED; legal gate for the in-process route |
| 18 | Revit Bridge | Terms §7: official paid "pro feature", needs Revit | Mechanism unknown; not a third-party path |
| new | Luminaire layout script warning | Layout files "may contain executable code" | Security note: never import untrusted layouts |

## New / updated risks
| ID | Risk | Mitigation |
|---|---|---|
| R10 | Terms §5(4) forbids RE; in-process knowledge from third parties derives from decompilation | Gate G-LEGAL; no use of such knowledge until DIAL clarifies |
| R11 | Third-party tools target other builds (`5.14.0.6`, `5.14.0.5`, `5.13.0.9593`) | Our build `5.14.1.2`; only one repo claims it; treat as hint |
| R12 | Single-hardware licence blocks CI/VM farms | Local-only integration tests |
| R13 | Reflection-RPC style bridges give agents unbounded power | Allow-listed operations only |
| R14 | UIA depends on locale/AutomationIds | Per-build UI maps, English UI first, read-back verification |

## Unresolved questions (updated)
Closed: Q3 (STF present in UI), Q8 (Terms located and read). Still open: Q1 (file-arg behaviour), Q2 (`.evo` container), Q4 (machine-readable exports), Q5 (`DialComService` role — not probed), Q6 (Revit Bridge schema), Q7 (AutomationIds), Q9 (version mapping). New: Q10 DIAL's position on automation/in-process hooks; Q11 STF specification availability; Q12 whether `Save STF`/IFC export include luminaires and results.

## Conclusion (revised)
Recommended path: **Hybrid** — file exchange (A) + UI Automation (B) first; native .NET (C) only after written clearance. See `INTEGRATION_STRATEGY_COMPARISON.md` and ADR-0002/0003. Smallest proving experiment: E-002 then E-004 (`PHASE1_EXECUTIVE_SUMMARY.md` §5).

---

# Experiment Update (2026-12-13): first real project
Details: `docs/reports/FIRST_REAL_PROJECT_EXPERIMENT.md`.
| # | Capability | New evidence | Status |
|---|---|---|---|
| 1/2 | Detect running DIALux, PID, version, responsiveness | Live: PIDs 25016/26224, 5.14.1.2, responding | **VERIFIED (implemented + tested)** |
| 2 | Main window / title | empty in agent session | BLOCKED: agent runs on an isolated desktop (EnumWindows = 0 windows) |
| 5 | Inspect project objects | `.evo` is a ZIP; ArchiveInfo/thumbnails/OutputSettings readable; objects are in binary `ProjectData.dat` | container VERIFIED; contents UNVERIFIED (not decoded) |
| 9 | Results exist in project | `Project/Results/*/Dataillumqt0.rsl` (binary) in 2 groups | presence VERIFIED; values not read |
| 12 | Safe save/backup | file-level copy + SHA-256 verified original untouched | VERIFIED (file level) |
| 8, 13, 17 | Calculate, STF round-trip, UIA | not possible from the agent desktop | BLOCKED |
New risk R15: agent cannot reach the user's desktop ? UI automation must run in the user's session.

## Repository stabilization update — 2026-12-25

The repository now has a package-installable CLI and an owner-run procedure for the two desktop experiments. This update is a source and test-infrastructure change; it does not add evidence that DIALux desktop automation works.

| Experiment | Prepared implementation | Current evidence status |
|---|---|---|
| E-002 UIA tree dump | Existing read-only scripts/uia_dump.ps1; owner procedure documented in docs/OWNER_RUN_EXPERIMENTS_E002_E003.md | UNVERIFIED until run in the user's interactive Windows desktop |
| E-003 project launch | scripts/run_owner_e003.ps1 launches only a supplied disposable .evo copy and records process/hash observations | IMPLEMENTED; UNVERIFIED until owner-run; process start alone is not proof the project opened |

The AI/CI environment remains blocked from the interactive desktop. The owner must return the E-002 tree dump, E-003 JSON evidence, DIALux build, Windows version, and manual dialog/window observations before either experiment can be upgraded to TESTED or VERIFIED. No native DIALux write capability is introduced by this stabilization work.
