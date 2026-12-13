# First Real-Project Experiment

Date: 2026-12-13 · Branch `research/phase1-investigation` · Evidence under `artifacts/experiments/first-dialux-project/` (git-ignored; contains project data).

**Headline:** DIALux was running and responsive, and the real project was safely copied and inspected at **file level**. **No interaction with the DIALux UI was possible** from this agent session (isolated desktop), so **no calculation, STF export/import, report export or UI Automation experiment was performed**. Nothing below claims otherwise.

Status vocabulary: **VERIFIED** (observed in this session), **BLOCKED** (cannot be done from here), **NOT DONE**.

## Environment [VERIFIED]
| Item | Value |
|---|---|
| DIALux | evo build **5.14.1.2** (`DIALux.exe`, `DIALux_x64.exe`; archive `Branch=mf_Patch2`) |
| Windows | Windows 11 Pro, NT 10.0.26300 |
| .NET (DIALux) | net8.0 (`runtimeconfig`), machine has 8.0.x/10/11 runtimes |
| Original project | `…\DIALux\Projects\Project.evo`, 1,808,133 bytes, created 2026-12-13 00:41, modified 00:45:27, SHA-256 `3AEA12F3…F227A35B`; sibling `Project.evo.bak` 38,795 bytes |
| Original after experiments | **unchanged** (same SHA-256 and mtime, re-checked at end) |
| Working copies | `work/Project_working_copy.evo` (identical hash), `work/Project_bak_copy.evo`, extraction in `work/x/` |

## Safety preparation [VERIFIED]
File exists; metadata and hash recorded; DIALux **was running**; branch `research/phase1-investigation`, tree clean at start; copy made before any inspection; `.gitignore` covers `artifacts/*`. Prior reports were authored by me earlier in this project; I relied on them from memory of this conversation rather than re-reading each file.

## Experiments
### E-005 Application detection — PARTIAL
- **Procedure:** `src/dialux-bridge/dialux_probe/process.py` (new) via PowerShell `Get-Process`; plus `scripts/uia_dump.ps1`.
- **Result [VERIFIED]:** two processes: `DIALux` PID 25016 and `DIALux_x64` PID 26224, both `Responding=True`, started 16:31:38, session 1 (same as the agent), paths `C:\Program Files\DIAL GmbH\DIALux\…`, file version 5.14.1.2. Also running: `Dial.Logging.Process`, `DialComService`.
- **Not obtainable [BLOCKED]:** main window title/handle = empty/0; `uia_dump.ps1` → `topLevelWindows=0, nodes=0` for both processes.
- **Root cause (diagnosed, not bypassed):** a system-wide `EnumWindows` from the agent shell returned **0 top-level windows**, and the agent's thread desktop is a non-default, randomly named desktop (window station `WinSta0`), i.e. the agent runs on an isolated desktop and cannot see the user's DIALux window. I treated this as an environment boundary and did **not** try to cross it (e.g. via scheduled tasks or session tricks).
- **Evidence:** `logs/probe_20261213.json`, `logs/uia_dump_DIALux_x64.txt`, `logs/uia_dump_DIALux.txt`.

### E-006 Open and inspect the project — FILE LEVEL ONLY
Opening it in DIALux: **BLOCKED** (same cause). I inspected the working copy's container instead.
- `.evo` is a **ZIP** (magic `50 4B 03 04`; also `.bak`) with 39 files **[VERIFIED]**: `ArchiveInfo/ArchiveInfo.xml`, `Thumbnail.png`; `Project/ProjectData/ProjectData.{xml,dat}`; `Project/ScenegraphScene`; `Project/Output/OutputSettings.xml`; `Project/InteractionManager/*`; `Project/Results/…` two result groups; `Project/ViewThumbnails/*`; `Project/ProductImage/*`.
- `ArchiveInfo.xml` (plain XML): title `Project`, app version `5.14.1.2`, min-compatible `5.14.1.0`, created 00:41:25, modified 00:45:27 (+02:00).
- `ProjectData.xml` is a **type schema** (148 persistence-object definitions such as `Building`, `Storey`, `StoreyContourBasedSpace…`, `LuminaireElement`, `LightScene`, `Workplane`…), **not instance data** — it shows what *can* be stored, not what this project contains. Instance data is in binary `ProjectData.dat`, which I did **not** parse (undocumented; guessing would violate "do not infer").
- `OutputSettings.xml` (report page configuration) lists page types incl. `CalculationObjectsPage`×4, `CalculationSurfacePage`×2, `RoomListPage`×2, `LuminaireListPage`×5, `LuminaireLayoutPlanPage`×2 — default report layout, **not** proof of content.
- **Results present:** `Project/Results/Group_119_…` and `Group_33_` each contain `Dataillumqt0.rsl` (≈1.14 MB, illuminance data, binary). So a calculation result was stored in the file at save time (inference from file names; the values are not decoded).
- **Visual evidence [VERIFIED, saved thumbnail]:** `outputs/view_thumb_1.png` — a plan view labelled **"Room 1"** (rectangular, inside an outer rectangle) with **isolines around one luminaire position** in the upper-left of the room, labels such as 25, 300, 500, 1000; `project_archive_thumbnail.png` — a 3D box view.
- **Inventory I can state:** ≥1 room ("Room 1"), ≥1 luminaire (isoline origin), a stored calculation result. **Cannot state:** room dimensions, ceiling height, wall/surface data, luminaire model, calculation surfaces, Em/Emin/Emax/U0 — would require DIALux UI or an undocumented binary parse.

### E-007 UI Automation interaction — BLOCKED
No UIA tree (0 nodes). No control names, AutomationIds, patterns or enabled-states recorded. Hypotheses from earlier reports stay **UNVERIFIED**. Needs a run in the user's interactive desktop.

### E-008 Native calculation — NOT DONE (BLOCKED)
Requires driving the UI (or in-process hooks, gated by ADR-0003). No values are reported. The stored `.rsl` results exist but are not decoded; no numbers are given.

### E-009 STF round-trip — NOT DONE (BLOCKED)
Requires *Save STF file*/*Load STF file* UI. Only static fact: the project container includes `InteractionManager/StfManager.{xml,dat}` (an STF-related state object with fields `StfVersionSimple`, `StfVersionCoords`, `StfFile` from the plain-XML schema) — meaning, not verified.

### E-010 Results and export — NOT DONE (BLOCKED)
No reports were exported. Only saved thumbnails were extracted (`outputs/`).

## Project inspection summary
| Item | Status |
|---|---|
| Building/storey geometry | schema only; instance not decoded |
| Rooms | "Room 1" visible in thumbnail (≥1); count not verified |
| Dimensions / heights / surfaces | **unknown** |
| Luminaires | ≥1 inferred from isolines in thumbnail; model unknown |
| Calculation areas | unknown (isolines imply a calculation surface) |
| Existing results | present in archive (2 groups, binary, not decoded) |

## Automation feasibility — what was actually automated
| Operation | Result |
|---|---|
| Detect DIALux process(es), PID, path, version, responsiveness | **Implemented and tested** (live run + 5 unit tests of parsing) |
| Detect main window / read window title | Implemented (fields reported) but **returns empty** in this session; not usable here |
| UIA tree inspection | Script exists; **0 nodes** in this session; untested against DIALux |
| `.evo` file validation and container inventory (read-only, hash, ZIP, ArchiveInfo, result groups) | **Implemented and tested** (unit tests on synthetic ZIP; live run on the real copy) |
| Open/calculate/export/STF/screenshot | **Not implemented; blocked** |
| Decoding `ProjectData.dat` / `.rsl` | **Investigated, not implemented** (undocumented binary; ADR-0003 legal gate on reverse engineering) |

## Findings that change the plan
1. **The agent cannot see the user's desktop** → all UI-driven experiments must run either in the user's own session (user-run scripts/harness) or in an environment where the agent shares the desktop. This is now the top blocker, ahead of any DIALux knowledge.
2. **`.evo` is a ZIP with readable parts** (ArchiveInfo, thumbnails, OutputSettings, schema) — enough for project *validation, versioning, backups and cheap "has results?" checks* without DIALux.
3. A saved project already contains native results; if DIALux's own export/report is used to obtain numbers, no re-calculation is needed for read-only inspection.

## Next steps
1. **Unblock UI access:** the user runs `powershell -NoProfile -File scripts\uia_dump.ps1 -ProcessName DIALux_x64 -MaxDepth 6 -OutFile uia_idle.txt` in their own PowerShell with the working copy open (E-005/E-007), and, if willing, performs *Save STF file*, *Print/Export PDF* manually while I diff the outputs (E-009/E-010 as "assisted" experiments).
2. Alternatively provide a harness in which the agent shares the interactive desktop (user decision; I will not circumvent the isolation).
3. Then: E-008 via UI (if UIA tree is usable), then Phase 2 `UiAutomationBackend`.
4. In parallel (no DIALux needed): extend `dialux_project` with backup/restore, "copy-on-write working copy" helper, and a validator CLI.

## Reproduce
```
python -m pytest -q
python scripts/experiment_probe.py --evo artifacts/experiments/first-dialux-project/work/Project_working_copy.evo --out artifacts/experiments/first-dialux-project/logs/probe.json
```
