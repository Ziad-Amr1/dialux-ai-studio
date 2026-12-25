# DIALux evo 14.1 UI Automation Findings & Owner Verification Request

**Target:** DIALux evo 14.1 (64-bit), executable build expected by this repository: `5.14.1.2`  
**Evidence date:** 2026-12-25  
**Evidence source:** Owner-provided UI Automation dumps captured from a disposable working copy.  
**Scope:** UIA-visible controls only. A visible control is not proof that its operation is safe or successful.

## 1. Runtime evidence received

The owner supplied six mode snapshots from one running DIALux process:

| Mode | Captured UIA nodes | Evidence status |
|---|---:|---|
| Project Info | 113 | Dump completed |
| Building Construction | 256 | Dump completed |
| Lighting Design | 233 | Dump completed |
| Results | 314 | Dump completed |
| Export | 253 | Dump completed |
| Output | 297 | Dump completed |

The process was reported as `DIALux_x64`, PID `31128`, responding, with a project title indicating a temporary `Project2_copy_...`. This is evidence of a disposable copy in the captured session, not proof that every future run uses a copy.

## 2. UIA tool inventory observed

### Building Construction mode

Observed tool tabs include:

- `DrawingTool`
- `IfcTool`
- `SiteTool`
- `StoreyTool`
- `BuildingOpeningTool`
- `FacadeElementTool`
- `SpaceTool`
- `RoomElementTool`
- `RoofTool`
- `CeilingTool`
- `OpeningTool`
- `FurnitureTool`
- `MaterialTool`

### Lighting Design mode

Observed tool tabs include:

- `LuminaireArrangementTool`
- `LampTool`
- `JointTool`
- `FilterTool`
- `LightSceneTool`
- `SpaceTool`
- `MaintenanceFactorTool`
- `EnergyPerformanceTool`
- `EmergencyLightingLuminaireArrangementTool`

### Export mode

Observed tool tabs include:

- `DwgExportTool`
- `IfcExportTool`

### Results and Output modes

The Results and Output mode snapshots were captured. Their selected-tool panels and export/report workflows still need focused inspection. The UIA tree also exposed calculation controls such as `CalculationButtonStart`, `CommonCalculationButton`, and `EnergyEstimationCalculationButtonStart`; these were disabled in the captured state.

## 3. Important interpretation limits

- These dumps establish that the named tabs/controls are exposed through UI Automation in the captured application state.
- They do **not** establish the fields, defaults, validation rules, or side effects inside each tool panel.
- A tool tab being enabled does not prove its operation can be completed through UIA.
- A disabled calculation button is not evidence that calculation is unsupported; it only records the state at capture time.
- The 3D viewport has previously appeared as an opaque WindowsFormsHost in UIA. Do not assume geometry can be drawn, selected, or edited through UIA.
- Do not implement native project writes, fixture placement, calculation, save, or export based only on tab names.

## 4. Owner verification request — one consolidated capture session

Please use **only the disposable DIALux test copy**. Do not use or save changes to the original/production project. Do not run a calculation, save, import, or export during this diagnostic capture.

### A. Confirm the target process and version

From the repository root, run:

```powershell
powershell -NoProfile -File scripts\dialux_ui.ps1 -Action status -ProcessId 31128
powershell -NoProfile -File scripts\dialux_ui.ps1 -Action version -ProcessId 31128
```

If the PID has changed, obtain the current DIALux PID and substitute it. Do not select a different DIALux window unless it is the disposable test copy.

### B. Capture the selected tool panels

For each item below:

1. Switch to the specified mode.
2. Click/select the named tool tab in the DIALux left-side tool panel.
3. Wait until the panel has finished updating.
4. Capture a fresh UIA dump.
5. Do not press any create, delete, apply, calculate, save, import, or export command.

Capture these tool panels:

| Mode | Select this tool tab |
|---|---|
| Building Construction | `IfcTool` |
| Building Construction | `SpaceTool` |
| Building Construction | `RoomElementTool` |
| Building Construction | `MaterialTool` |
| Lighting Design | `LuminaireArrangementTool` |
| Lighting Design | `LampTool` |
| Lighting Design | `LightSceneTool` |
| Export | `DwgExportTool` |
| Export | `IfcExportTool` |

After selecting each tool, run:

```powershell
powershell -NoProfile -File scripts\dialux_ui.ps1 -Action dump -MaxDepth 24 -MaxNodes 8000 -ProcessId 31128
```

Save each output as a separate JSON file with a clear name, for example:

- `uia-selected-IfcTool.json`
- `uia-selected-SpaceTool.json`
- `uia-selected-RoomElementTool.json`
- `uia-selected-MaterialTool.json`
- `uia-selected-LuminaireArrangementTool.json`
- `uia-selected-LampTool.json`
- `uia-selected-LightSceneTool.json`
- `uia-selected-DwgExportTool.json`
- `uia-selected-IfcExportTool.json`

### C. Inspect Project Tree

1. Return to the mode where the Project Tree is visible.
2. Expand the Project Tree and its top-level nodes using the normal UI.
3. If safe, expand the building, storey, and room branches without editing any element.
4. Capture a dump after expansion:

```powershell
powershell -NoProfile -File scripts\dialux_ui.ps1 -Action dump -MaxDepth 28 -MaxNodes 10000 -ProcessId 31128
```

Save as `uia-expanded-project-tree.json`.

### D. Inspect the File menu

1. Open the **File** menu only; do not choose a command.
2. Capture the UIA tree while the menu is expanded.
3. Save as `uia-file-menu-expanded.json`.
4. Close the menu with Escape.

This is intended to reveal menu item names and AutomationIds for import/export commands without executing them.

### E. Deliver the evidence

Please provide the JSON files listed above together in one ZIP archive, or one combined text file containing each complete JSON dump with its filename as a heading.

Before sharing, redact personal usernames and unrelated private file paths. Keep AutomationIds, control names, enabled states, control types, and supported UIA patterns intact.

## 5. What the next implementation may do after review

After reviewing the focused panel dumps, the engineering work can be scoped to:

1. Add a read-only UIA inspection action for the selected tool panel and Project Tree.
2. Add narrowly allow-listed panel selection only where a unique AutomationId and safe post-action state can be verified.
3. Map IFC import and export dialogs without executing them during discovery.
4. Map room/space and luminaire arrangement property fields.
5. Add an end-to-end test only for actions with explicit preconditions, post-action read-back, and a disposable-copy boundary.

## 6. Safety and acceptance criteria

A native write action is not accepted merely because UIA can invoke a button. Before enabling it, require:

- Exact target process and expected DIALux build validation.
- Disposable-copy-only enforcement.
- Unique control identification; fail closed on zero or multiple matches.
- Explicit preconditions and enabled-state checks.
- Post-action read-back proving the intended object or setting exists.
- Clear timeout/error handling.
- No automatic save of the source/original project.
- A repeatable owner-run test with recorded before/after evidence.

**Current status:** UIA mode/tool-tab inventory received. Focused selected-panel maps, Project Tree contents, and expanded File-menu commands are still required. Native room creation, luminaire placement, native calculation, and native export remain unverified and must stay gated.
