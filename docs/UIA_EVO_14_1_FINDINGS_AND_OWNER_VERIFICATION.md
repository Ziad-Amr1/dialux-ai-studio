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

**Status at initial documentation commit:** UIA mode/tool-tab inventory received. The focused selected-panel maps, Project Tree contents, and expanded File-menu command list were requested at that point. The second evidence batch below supersedes this initial status.


## 7. Second evidence batch received — 2026-12-25

The owner supplied focused selected-tool captures, a status/version check, an expanded Project Tree capture, and an expanded File menu. The captured process remained `DIALux_x64`, PID `31128`, responding. The title continued to point to the temporary test document `Project2_copy_20261225_152347.evo*` under the local `opencode/dialux_e2e` temp folder.

The version endpoint returned:

- File version: `5.14.1.2`
- Product version: `5.14.1.2+95d301867fbae79e6a7ba4c1d02d51cac76c25be`
- Exact expected build match: `true`
- `ui_map_verified=false`
- `native_write_enabled=false`

The exact build match is a useful preflight result, not permission to enable native project writes or calculations.

### 7.1 Selected tool panel findings

| Tool | UIA evidence observed | What it proves — and what it does not |
|---|---|---|
| `LightSceneTool` | Enabled commands: create a scene for a room/space, duplicate a scene, create an empty scene, create an obtrusive-light scene. Name and Description text boxes are exposed. The list shows `Light scene 1` and `Emergency light scene`. | Scene-management UI and editable fields are exposed. No scene was created or edited, and no post-action result was tested. |
| `LuminaireArrangementTool` | Rectangle, polygon, circle, line arrangement, and individual luminaire placement controls are enabled. Automatic arrangement from spaces and replace-selected/replace-all controls are disabled in this state. An active catalog luminaire is shown: Dialight DuroSite LED End-to-End Linear 4000 Lumens, 2 Foot, Medium Distribution, Clear Polycarbonate Lens; type code `LAE2MB3BNANNGN`. Photometric fields and fitting selection controls are exposed. | DIALux exposes arrangement modes and luminaire properties. The dump does not prove coordinate-based placement, aiming, rotation, or a successful model insertion. The active luminaire may be the catalog prototype; it is not proof that a fixture is already placed in the project. |
| `LampTool` | The panel says no luminaires, or no luminaires of the same type, are selected; `aid_Datasheet` (Lamp comparison) is disabled. | Comparison is selection-dependent. This capture does not establish that lamp comparison is unavailable in a project with an appropriate selection. |
| `SpaceTool` | Rectangle, circle, and polygon space-drawing controls are enabled. Exclude-subspace and adjust-space-to-walls controls are disabled. The panel says `No space selected`. | Drawing modes are exposed. The actual contour-drawing interaction still depends on the opaque CAD viewport and has not been verified. |
| `RoomElementTool` | Rectangular and polygonal room-element drawing controls are enabled; circular drawing is disabled. The visible catalog entries are Beam, Column (rectangular), Column (round), Platform, and Ramp. | The catalog and drawing-mode controls are discoverable. Placement and geometry editing are not proven by a visible control or catalog entry. |
| `MaterialTool` | Pick material, create colour material, create texture material, and apply reflectance to surfaces are enabled. Apply material, replace material, and change reflectance of room surfaces are disabled. The panel says `No material selected` and the MaterialName field is disabled. | These are state-dependent material controls. No material was created, applied, replaced, or edited by this inspection. |
| `IfcTool` | The panel reports `This is not an IFC project`. | This contextual tool is not available for the current non-IFC project; it is not evidence of a general-purpose building IFC export path. |
| `DwgExportTool` | `Export to new file` and `Export to existing file` are enabled. Layer configuration is represented by a DataGrid with a site-scoped configuration row. Format exposes an AutoCAD-version ComboBox; Scale exposes a unit-of-measure ComboBox. | The DWG export UI and configuration controls are discoverable. No export was run. Existing-file export is potentially destructive and must remain blocked by default. |
| `IfcExportTool` | `aid_ExportIfc` (Export to new file) is disabled. The hint states that the complete lighting installation is exported to a separate IFC model and that the current project contains no luminaires. | Lighting-installation IFC export is not available in this captured state. Do not generalize this to other IFC workflows. |

**Important UIA limitation:** most controls expose names, AutomationIds, enabled states, and patterns, but this dump does not consistently include current `ValuePattern` values, selected ComboBox items, or validated side effects. A `Button` with `InvokePattern` is only an exposed action surface, not proof of successful operation.

### 7.2 Project Tree capture

The Project Tree is exposed as a `FilterTreeControl` containing a `ListBox`, not as a conventional UIA `Tree` control. The capture exposes a search TextBox and filter/hidden-object controls. Visible entries include:

- `Site 1`
- `Coordinate system`
- `Light scenes`
- `Furniture and objects`
- `3 1`

The capture reports `Hidden objects: 0` but also displays `Filters active`. The list contains expand checkboxes on some entries, and the captured rows do not establish a complete building/storey/room inventory. Treat this as a partial tree snapshot only; do not use it to claim that no other objects or levels exist.

### 7.3 File menu capture

The expanded File menu exposes enabled entries for New project, Open, Close, Save, Save As, Import, Print preview, Print, Settings, Recent projects, and Exit. `Import` is expandable, but the Import submenu was not opened in this capture.

The presence of enabled Save/Save As/Import/Print controls does not authorize invoking them. In particular, Save can persist changes to the currently open project, and the repository policy must continue to prevent writes to an original or production project.

## 8. Updated implementation decision

The evidence is now sufficient to improve **read-only UIA discovery and state reporting** for the focused panels, but it is not sufficient to ship automatic native editing.

Recommended boundaries:

1. **Safe to scope next:** read the selected tool name, visible text, AutomationIds, enabled state, available UIA patterns, Project Tree rows, and panel messages. Fail closed if the target process/build cannot be identified.
2. **Possible later, behind a disposable-copy gate:** invoke a tool-mode button only after a dedicated test confirms the expected active-mode state and confirms that no pointer geometry operation is triggered merely by selecting it.
3. **Not enabled:** creating/editing spaces or room elements, creating/editing light scenes, creating/applying materials, placing/aiming/replacing luminaires, saving a native project, or running a native calculation.
4. **DWG export remains gated:** the new-file export path may be investigated on a disposable copy with output constrained to the configured workspace. Existing-file/patch export must remain blocked unless a separate explicit overwrite policy and verified backup/target checks are designed.
5. **IFC lighting export remains unavailable in this captured state:** the export button was disabled because the project had no luminaires.

The calculation controls (`CommonCalculationButton`, `CalculationButtonStart`, and `EnergyEstimationCalculationButtonStart`) were disabled in the supplied states. This is a state observation only, not proof that native calculation is unsupported.

## 9. Remaining owner verification — only if deeper implementation is requested

The current batch answers most of the requested panel-discovery questions. The following read-only captures would close the remaining gaps:

### A. Fully expand the Project Tree

On the disposable copy only, expand `Site 1`, `Light scenes`, and `Furniture and objects` recursively wherever an expand checkbox is available. Do not edit or delete an item. Capture the complete list after each expansion and preserve the visible `Filters active` state. Do not clear filters unless you first capture the filtered state and confirm that clearing them is safe.

### B. Inspect the Import submenu

Open **File > Import** to expand its submenu only. Do not select an import format or file. Capture the menu items and AutomationIds, then close the menu with Escape.

### C. Inspect export configuration values without exporting

In `DwgExportTool`, expand Layer, Format, and Scale if needed. Capture visible row labels, current ComboBox selections, and dropdown options. If opening a dropdown, close it with Escape. Do not invoke `Export to new file` or `Export to existing file`.

### D. Results and Output panels

Capture focused panel dumps for Results and Output modes, including visible report/documentation controls. Do not start a calculation, generate a report, print, or export.

### E. Value read-back for future property handlers

For enabled text fields and ComboBoxes, capture `ValuePattern.Current.Value` or the selected item/value where the UIA provider exposes it. Keep the AutomationId and parent tool name alongside each value. Do not type into fields or change selections.

**Updated status:** selected-panel evidence received for all nine requested tools; Project Tree and File menu evidence received; the File > Import submenu and complete recursive tree are still unverified. Native writes, calculation, geometry operations, and exports remain gated.
