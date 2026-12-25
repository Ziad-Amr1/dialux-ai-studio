# Action & Control Capability Matrix

**Audit baseline:** `main` at `871a1ca2fec460e0e9a1a7cad815304bcf3423d1`  
**Scope:** repository code/tests plus owner-provided DIALux evo 14.1 UIA dumps; native write actions have not been verified end-to-end against the local desktop.  
**Rule:** source implementation and unit tests do not prove an action works against DIALux evo.

## Summary

| Layer | Repository evidence | Status |
|---|---|---|
| Handler registry | `src/mcp-server/dialux_mcp/handlers.py` | Implemented in-process registry |
| MCP protocol server | No runnable MCP server entry point was present | Added in this branch; stdio transport |
| MCP tool schemas | No per-tool MCP input schemas were present | Added in this branch |
| UI Automation client | `dialux_uia/client.py` allows status/version/modes/dump/select-mode/select-tool/invoke-tool-action/open-copy/import/calculate | Implemented; native actions remain opt-in and bounded |
| PowerShell UI driver | `scripts/dialux_ui.ps1` supports status/version/modes/dump/select-mode/select-tool/invoke-tool-action/open-copy/import-luminaire/calculate | Syntax verified in CI; live actions still require owner test |
| Exterior proposal/calculation | `layout.py`, `calculation.py`, `facade.py` | External layout, calculation, facade proposals and bounded aiming optimization |
| Native DIALux writes | Registry entries are planned and return `CAPABILITY_UNSUPPORTED` | Not implemented |
| Native calculation | Opt-in button invocation on an exact-path-verified workspace copy; observes a possible disabled-to-enabled UI lifecycle | Partial; calculation success and native result values remain unverified |
| Luminaire insertion/aiming | The DrawPoint/DrawLine/DrawRectangle etc. native commands can be armed from the selected LuminaireArrangementTool; 3D viewport gesture and object read-back are not implemented | Partial command arming; actual placement not automated |
| Calculation surface creation | Rectangle/circle/polygon contour commands can be armed from SpaceTool; viewport gesture and resulting Space read-back are not implemented | Partial command arming; actual creation not automated |
| Save/export automation | Native OutputTree render command can be invoked; the Save as menu can be expanded and available formats read | Partial preview/menu discovery; save dialog and file write remain unimplemented |

## Executable MCP inventory

The MCP server exposes registry entries with a non-null handler and status other than
`planned`. All calls pass through the shared execution policy in `dispatch`. File-writing
handlers are exposed but can create only new outputs inside `DIALUX_AI_WORKSPACE`; the same
rule applies to CLI dispatch. Persistent application actions are denied by default and use
local environment opt-ins. The status prefix is included in each tool description.

| Tool | Registry status | Effect |
|---|---|---|
| `dialux_list_capabilities` | implemented | Lists the full registry, including planned capabilities |
| `catalog_load_local` | implemented | Reads user-selected local IES/LDT files |
| `catalog_search_local` | implemented | Searches metadata in a user-selected local catalog |
| `bim_inspect_ifc_materials` | implemented | Read-only IFC material inspection |
| `bim_propose_material_plan` | implemented | Produces a proposal only |
| `design_calculate_facade` | partial | External vertical illuminance calculation |
| `dialux_evo_version` | partial | Reads the running executable version |
| `dialux_open_working_copy` | partial | Copies source and opens only the workspace copy; workspace required |
| `dialux_select_mode` | partial | Changes the active UI mode; automatic session action |
| `dialux_select_tool` | partial | Selects one captured allow-listed tool tab by unique AutomationId and verifies selection; session UI only |
| `dialux_invoke_tool_action` | partial | On an opt-in verified workspace copy, invokes only captured action IDs under a selected tool: space contour, luminaire arrangement or OutputTree report render. Draw/place requires a separate viewport gesture; report preview is not a PDF export |
| `dialux_inspect_project_tree` | partial | Read-only snapshot of currently visible ProjectTreeTool list items, names/AutomationIds, expanded state and active-filter warning; it does not expand groups or clear filters |
| `dialux_inspect_import_menu` | partial | Expands File > Import and lists visible MenuItem options; it never selects a format, opens a file or commits an import |
| `dialux_inspect_active_luminaire` | partial | Reads visible active-luminaire identity texts and technical metadata fields; it is a catalog/panel definition, not proof of a placed instance |
| `dialux_inspect_report_save_menu` | partial | Requires OutputTreeTool/report preview, checks the OutputMode report viewer, then expands the observed `MenuSaveAs` / `Save as...` menu at window scope and lists visible format options; does not choose a format, open a save dialog or write a file |
| `dialux_import_luminaire_file` | partial | Submits a local photometry file through File > Import when catalog-import opt-in is enabled; placement is not included |
| `dialux_ui_status` | partial | Reads UI/process status |
| `dialux_launch` | partial | Launches an explicitly supplied executable only when launch opt-in is enabled |
| `dialux_read_native_report` | implemented | Reads a user-supplied DIALux PDF report |
| `dialux_ui_dump` | partial | Reads a bounded UI Automation tree |

| `dialux_run_calculation` | partial | Opt-in button invocation on an exact-path-verified workspace copy; observes a bounded button lifecycle but does not verify successful completion/results |
| `design_propose_layout` | implemented | Produces a placement proposal; no DIALux writes |
| `design_propose_facade_layout` | implemented | Generates a single-row facade placement/aim proposal and external vertical-lux evaluation |
| `design_optimize_facade` | implemented | Bounded coordinate search adjusts aim points against external lux/uniformity/hotspot targets; no DIALux writes |
| `design_parse_requirements` | implemented | Validates tagged lighting requirements |
| `luminaire_configure_variant` | implemented | Validates variant metadata; does not mutate photometry |
| `design_calculate_external` | implemented | External horizontal illuminance calculation |
| `facade_build_rgb_gldf` | implemented | Creates a new GLDF only inside the configured workspace |
| `dialux_prepare_import_handoff` | implemented | Creates a new handoff manifest only inside the configured workspace |

## Workspace-scoped file writes and planned native writes

The GLDF builder and handoff-manifest generator are file writes, not native DIALux project
writes. They are exposed through MCP and CLI but can create only new files inside
`DIALUX_AI_WORKSPACE`; overwrites and out-of-workspace destinations are denied.

The following native DIALux write handlers remain planned and intentionally return
`CAPABILITY_UNSUPPORTED`:

- `dialux_create_project`
- `dialux_create_room`
- `dialux_modify_room`
- `dialux_place_luminaires`
- `dialux_apply_facade_design`
- `dialux_configure_luminaire`
- `dialux_configure_calculation`
- `design_apply_proposal`
- `dialux_restore_backup`

## Important limitations for the exterior project

The repository can submit a supported local IES/LDT/GLDF/ULD photometry file through the native File > Import dialog (when catalog-import opt-in is enabled), prepare external calculations from verified IES photometry, and calculate a vertical facade grid. The import action only confirms that the file dialog closed; it does not prove that DIALux accepted the photometry. A new opt-in `dialux_invoke_tool_action` can invoke only these observed control pairs: LuminaireArrangementTool with DrawRectangle/DrawPolygon/DrawCircle/DrawLine/DrawPoint; SpaceTool with rectangle/circle/polygon contour; OutputTreeTool with RenderProjectDocument. It requires exact build 5.14.1.2, a full active-document path inside the workspace working-copies folder, a unique selected tool tab and a unique enabled descendant button. Draw/place calls only arm the DIALux command: 3D viewport gestures and native object read-back are not implemented. Output rendering is reported ready only when the native report viewer and Print button are observed; PDF export is not performed. Native calculation completion/results remain unverified. The execution policy removes per-call confirmation booleans for ordinary actions, confines generated files to a configured workspace, and keeps persistent catalog import/launch opt-in.

Adding MCP registration does not solve the observed viewport limitation (no UIA drag/drop or
geometry patterns). A local, version-specific interactive test is still required before adding
native write actions.

## Verification required on the user's Windows workstation

1. Install the SDK: `python -m pip install "mcp>=2,<3" jsonschema defusedxml`.
2. Start the server from the repository root: `python scripts/run_dialux_mcp.py`.
3. Connect an MCP client over stdio and confirm the tool list matches the executable inventory.
4. Invoke `dialux_list_capabilities`; confirm native write tools remain planned.
5. On a disposable DIALux project only, verify status/version, select SpaceTool and invoke `aid_AddRectangleContour`; complete a small test contour manually in the viewport, then confirm the new Space in Project Tree. Invoke `dialux_inspect_project_tree` and verify the tree entry; note any active filters/collapsed groups. Repeat for LuminaireArrangementTool + `aid_DrawPoint` and verify the placed luminaire identity/position. The invoke action itself does not complete either viewport gesture.
6. Select OutputTreeTool, invoke `aid_RenderProjectDocument`, confirm the native report viewer and Print button, then save a test PDF manually inside the workspace and parse it with `dialux_read_native_report`.
7. Only after a disposable-copy owner test, separately evaluate the opt-in native calculation button lifecycle. A button state cycle is not a completion/result read-back.
8. Do not enable broader native writes until every action has a unique control map, preconditions, post-action object read-back and rollback evidence.

## Safety boundary

This repository change only adds the allow-listed invoke path. No DIALux project was opened or edited by this code change. The invoke path requires a local opt-in and a verified workspace copy; it reports that no project element creation or project write was verified. No private DIALux API, reflection, injection, or undocumented IPC was added.


## Latest implementation update — four-stage workflow audit

Based on `main` at `871a1ca2fec460e0e9a1a7cad815304bcf3423d1` and the owner-provided DIALux evo 14.1 UIA captures:

| Stage | New code capability | Truthful state |
|---|---|---|
| 1. Native UI control | `dialux_select_tool` selects one of the captured tool tabs by exact allow-listed AutomationId, requires a unique enabled TabItem and reads back `IsSelected`. | Session UI selection is implemented. Geometry placement inside the 3D viewport is still blocked: the viewport is not exposed as a verified geometry control. |
| 2. Facade workflow | `design_propose_facade_layout` creates explicit positions/aim points from user-supplied dimensions, IES photometry, count, setback and target height; it also runs the external vertical-grid estimator. | External proposal + estimate implemented. No native placement is performed. |
| 3. Native calculation | `dialux_run_calculation` verifies build 5.14.1.2, exact active project path inside the workspace working-copies folder, one unique enabled Calculate button and its `CalculationCommandText` child; it observes the button plus the documented “Cancel calculation” label transition for a bounded period. | Partial. A label/button return-to-idle cycle is not proof of successful calculation. Native result read-back still requires a user-exported PDF. |
| 4. Iteration | `design_optimize_facade` runs bounded coordinate search over aim points and compares external average lux, U0 and hotspot targets. | External iteration implemented. Native calculate → read native results → edit native scene loop is not implemented. |

The facade optimizer leaves luminaire mounting coordinates, quantity, type and photometry unchanged. Its scope is only aim-point adjustment in an external proposal. All native geometry write, native save and native export handlers remain unavailable.


## Owner-captured native controls added in this update

| DIALux tool | Allowed AutomationIds | Effect of invoke call |
|---|---|---|
| `LuminaireArrangementTool` | `aid_DrawRectangle`, `aid_DrawPolygon`, `aid_DrawCircle`, `aid_DrawLine`, `aid_DrawPoint` | Arms the selected arrangement command only; a user viewport gesture and object read-back are still required |
| `SpaceTool` | `aid_AddRectangleContour`, `aid_AddCircleContour`, `aid_AddPolygonContour` | Arms the selected Space contour command only; a user viewport gesture and Space read-back are still required |
| `OutputTreeTool` | `aid_RenderProjectDocument` | Renders the native report preview; the tool checks for the report viewer and enabled Print button but does not create a PDF |

The native command invoke API is not a generic click primitive. It enforces exact tool/action pairs in Python and again in PowerShell, selected-tab context, unique descendant button identity, enabled state, exact build, and workspace-copy path. The separate `DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1` opt-in is required.


### Project Tree read-back limits

`dialux_inspect_project_tree` requires the captured `ProjectTreeTool` tab to be selected. It returns only currently visible `ListItem` nodes and their visible labels/AutomationIds, plus whether the UI displays `Filters active`. It does not clear filters, reveal hidden elements or expand collapsed nodes. A missing node in this snapshot is therefore not proof that an object does not exist.


### IFC wizard discovery gate

The owner-provided File menu dump exposes a `File` MenuItem and an expandable `Import` MenuItem. `dialux_inspect_import_menu` now expands these UI-only menus and returns the available child MenuItems. It does not select IFC or open the wizard. The next gate is to capture the actual IFC file chooser/import wizard on evo 14.1, map each step and only then add individually verified commands. DIAL's documented wizard includes model selection, import method/reflectance options and a final Finish action; Finish is the actual project-changing commit and must remain separately gated.


### Active luminaire metadata boundary

`dialux_inspect_active_luminaire` reads the currently visible LuminaireArrangementTool active-luminaire panel: identity texts, LuminaireIndex, LuminaireLabel, total luminaire flux, connected load, efficacy and selected equipment when exposed. The UIA capture labels this panel “Active luminaire”; these fields describe the active/catalog luminaire definition and do not prove an instance exists in the 3D scene. Use Project Tree presence and a native instance/property view after placement for that verification.


### Native report Save as menu discovery

`dialux_inspect_report_save_menu` requires the selected `OutputTreeTool`, a confirmed `StiWpfViewerControl`, an enabled `ButtonPrintDocument`, and one unique `MenuSaveAs` Menu with one child MenuItem visibly labelled `Save as...`. It expands that menu if the UIA pattern permits and returns visible nested MenuItems. It does not choose a format, open a file dialog or write a PDF. Once the owner supplies the observed format-option IDs and save-dialog UIA dump, a separate workspace-confined save operation can be designed and tested.
