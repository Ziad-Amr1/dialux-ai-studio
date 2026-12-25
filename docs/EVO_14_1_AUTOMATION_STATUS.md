# DIALux evo 14.1 / IFC material intelligence status

Target executable file version: **5.14.1.2** (DIALux evo 14.1 Patch 2).

## Implemented in this branch

### IFC material inspection

MCP tool: \`bim_inspect_ifc_materials\`

- Reads IFC STEP text without modifying the source file.
- Finds common building elements (walls, slabs, roofs, windows, doors, curtain walls, columns, beams, coverings, plates, members and related types).
- Follows common IFC material assignments: direct \`IfcMaterial\`, layer sets/usages, constituent sets and profile sets/usages.
- Reads reflectance-like values from attached \`IfcPropertySet\` / \`IfcPropertySingleValue\` properties.
- Normalizes percentage-like numeric values (for example 72) to a 0–1 fraction.
- Preserves IFC entity IDs, GlobalIds, object names, material names and the source property-set reference.

### Reflectance proposal

MCP tool: \`bim_propose_material_plan\`

- Creates a material-by-material review plan.
- Recognized material names can receive explicitly labelled preliminary profiles and ranges.
- Existing IFC reflectance properties are preserved as current values.
- Unknown, glazing, mirror and specular-metal materials are not assigned invented diffuse reflectance values.
- Optional user overrides are accepted only as proposed values.
- Every item requires approval; \`applied\` remains false.
- The IFC file and DIALux project are never modified by these tools.

The profile values are design starting points only. They are not manufacturer measurements, laboratory measurements, EN/ISO compliance values, or universal constants. Confirm real surface finishes and the project calculation method before using them.

### DIALux executable-version preflight

MCP tool: \`dialux_evo_version\`

- Reads the file version of a running DIALux executable through the normal Windows process/file metadata surface.
- Reports whether it exactly matches the expected build \`5.14.1.2\`.
- Does not inspect private DIALux assemblies, send input, change the project, or enable write operations.
- Even an exact build match leaves \`ui_map_verified=false\`, \`native_write_enabled=false\`, and \`calculation_enabled=false\` until a real UI control map is captured and the actions are tested on a disposable local project.

## Still not implemented / not verified

| Capability | Current state |
|---|---|
| Import IFC into a live DIALux project | Supported by DIALux workflow, but agent does not automate the wizard |
| Apply selected IFC reflectance/material changes into a DIALux project | Not implemented |
| Extract complete IFC geometry, room boundaries and calculation zones | Not implemented by this material reader |
| Automatically select manufacturer luminaires from online catalogs | Not implemented; existing catalog works on supplied local IES/LDT data |
| Select captured DIALux tool tabs | Partial: allow-listed tool-tab selection by unique AutomationId with selected-state read-back; session UI only |
| Arm native space contours | Partial: `SpaceTool` rectangle/circle/polygon contour button can be invoked on a verified disposable copy; the viewport gesture and new Space read-back remain manual |
| Arm native luminaire placement | Partial: `LuminaireArrangementTool` rectangle/polygon/circle/line/point action buttons can be invoked on a verified disposable copy; the viewport gesture and placed luminaire read-back remain manual |
| Render native report preview | Partial: `OutputTreeTool/aid_RenderProjectDocument` invoked and native viewer + enabled Print button checked; no PDF is saved |
| Inspect native Project Tree | Partial: read-only visible ListItem labels/AutomationIds and expansion indicators after `ProjectTreeTool` is selected; warns when filters are active, does not expand or clear them |
| Inspect File > Import | Partial: expands the File and Import menus and lists visible import options; does not select a format, choose a file or import a model |
| Inspect active luminaire panel | Partial: reads visible active/catalog luminaire identity and photometric fields (index, label, flux, load, efficacy, equipment); does not prove an instance is placed |
| Inspect report Save as menu | Partial: checks native report viewer + Print readiness, expands `MenuSaveAs` and reads visible format options; no file/dialog is opened or saved |
| Invoke native DIALux calculation | Partial: opt-in trigger checks exact build, active project path under the workspace working-copies folder, and a unique enabled button; observes button lifecycle only |
| Verify native calculation completion/results | Not implemented: native PDF export/read-back is still required for result evidence |
| Export native results and lighting IFC automatically | Not implemented |
| Optimization loop against native results | Not implemented |
| End-to-end acceptance on DIALux 5.14.1.2 | Pending local interactive test |

## Why native automation is still gated

The installed build and owner-provided UIA trees for DIALux evo 14.1 build 5.14.1.2 are known. The captures identify the visible tool panels, action buttons, enabled states and supported patterns. The UI bridge now invokes only the captured SpaceTool/LuminaireArrangementTool actions and the OutputTree render command, after selected-tab and button verification. It still does not send the follow-up viewport gesture or read a created object back. It cannot prove that the Calculate button finishes a calculation. The current CI runner does not have the user's licensed DIALux desktop. A successful Python test cannot prove a live DIALux UI action.

The repository ADRs also prohibit private API calls, reflection into vendor assemblies, injection, and decompilation-derived integrations until DIAL provides written clarification or legal advice. This implementation uses IFC/GLDF file exchange and the public Windows UI Automation surface only.

## Local verification procedure

Run these commands in an interactive PowerShell session on the Windows machine where DIALux is installed.

1. Open DIALux evo 14.1 Patch 2 and open a **disposable copy** of a project. Do not use the only/original project.
2. From the repository root, inspect the running executable version:

   \`\`\`powershell
   powershell -NoProfile -File scripts\\dialux_ui.ps1 -Action version
   \`\`\`

3. Capture a bounded, read-only UI tree:

   \`\`\`powershell
   New-Item -ItemType Directory -Force artifacts | Out-Null
   powershell -NoProfile -File scripts\\dialux_ui.ps1 -Action dump -MaxDepth 8 -MaxNodes 3000 |
       Out-File -Encoding utf8 artifacts\\uia-evo-14.1.2.json
   \`\`\`

4. Review the output for private project titles, paths, usernames or other sensitive information before sharing it.

The UI dump is read-only. `select-tool` changes session tab context only. `dialux_invoke_tool_action` can arm an allow-listed draw command or render the native report preview after `DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1` and the exact build/path/tab/button checks; it does not complete a viewport gesture, prove object creation or save a PDF. The separate opt-in `calculate` action reads the `CommonCalculationButton` and its `CalculationCommandText` child, observing the documented “Cancel calculation” label while running and the return-to-idle button/label state. This is still only a UI lifecycle signal, not proof of successful completion or valid native results. Do not enable any of these on a production project.

## Acceptance gates for native calculation

A version-specific calculation workflow is not considered complete until all of these pass on a disposable local project:

1. Detect DIALux process and exact executable build.
2. Import a test IFC and verify the imported building/room structure.
3. Verify imported surface reflectance in the DIALux UI or supported export.
4. Import a known test luminaire and verify its photometry identity.
5. Select `SpaceTool`, invoke `aid_AddRectangleContour` on a disposable copy, manually complete a simple contour in the 3D viewport, then call `dialux_inspect_project_tree` and confirm the visible Space entry. Check the returned `filters_active` flag and expand relevant groups manually if completeness matters.
6. Select `LuminaireArrangementTool`, invoke `aid_DrawPoint`, manually place one known test luminaire in the viewport, then call `dialux_inspect_project_tree` and confirm the visible luminaire entry. The current tree reader does not expose reliable luminaire XYZ/aim coordinates; inspect the selected luminaire's native property panel and record its values separately.
7. Select `OutputTreeTool`, invoke `aid_RenderProjectDocument`, confirm the report viewer and Print button, save a test PDF manually inside the workspace, and parse it with `dialux_read_native_report`.
8. On a disposable copy only, opt in to `dialux_run_calculation`, record the button lifecycle, and independently verify the native calculation completed.
9. Compare a small reference calculation and document tolerances. Repeat on a copy, interrupt a calculation, and verify that failure handling leaves the source untouched.

Passing CI covers the parser, handlers and pure-Python tests. It does not satisfy the local DIALux acceptance gates above.


## Owner UIA evidence and four-stage implementation update

The owner supplied focused UIA dumps for `IfcTool`, `SpaceTool`, `RoomElementTool`, `MaterialTool`,
`LuminaireArrangementTool`, `LampTool`, `LightSceneTool`, `DwgExportTool` and `IfcExportTool`,
plus a status/version result, expanded Project Tree and expanded File menu. The executable
reported an exact file-version match for `5.14.1.2`. The Project Tree capture showed
`Filters active` and is not a complete inventory of the building model.

Current stage status:

1. **Native UI control — partial:** `dialux_select_tool` selects an exact allow-listed tool tab only if there is one unique enabled TabItem and reads back `IsSelected`. This changes UI context, not project data. It does not automate the opaque 3D viewport.
2. **Facade workflow — external implementation:** `design_propose_facade_layout` generates explicit mounting and aim coordinates and runs the external vertical-grid calculator from a user-supplied Type-C IES file. It is a proposal, not a DIALux scene edit.
3. **Native calculation — partial:** `dialux_run_calculation` requires the local `DIALUX_AI_ALLOW_CALCULATION=1` opt-in, exact executable version, exactly one process, the full active document path inside `DIALUX_AI_WORKSPACE/working-copies`, and one uniquely identified enabled `CommonCalculationButton`. It observes the `CalculationCommandText` label (including the “Cancel calculation” running state) and Calculate-button enabled state for a bounded interval. It always reports `completion_verified=false`.
4. **Iteration — external implementation:** `design_optimize_facade` runs a bounded aim-point coordinate search against explicit external average-lux, uniformity and hotspot targets. It changes aim points only in the returned proposal, not in DIALux.

Still not proven: native geometry placement/aiming, calculation success, native result read-back without a user-exported PDF, and automatic native report export. These remain release gates, not presumed capabilities.


## IFC import route for DIALux evo 14.1

DIAL's documented import process is a multi-step native wizard: select IFC content, choose the import processing method (new/old method from evo 13 onward) and reflectance handling, then Finish to create the imported objects in DIALux's internal data structures. In evo 14.1 multiple IFC files can be selected into one import operation, but they must use a shared coordinate system. The agent does not yet automate this wizard end-to-end; obtain and validate the step-specific UIA controls on the exact installed build before adding any Finish/commit action.

- [DIALux: Tips for a successful IFC import](https://evo.support-en.dial.de/support/solutions/articles/9000118341-tips-for-a-successful-ifc-import)
- [DIALux evo 14.1 release notes: multiple IFC models](https://www.dial.de/en-GB/news/dialux-evo-141-combine-ifc-models-and-create-custom-skies)

For building imports, verify the IFC contains a coherent building/storey/space structure and the corresponding walls, slabs/floors, partitions, windows/doors and roof components. For other structures (roads, bridges, landscape), DIAL describes assigning components to the IFC Site. Import failures may be recorded by DIALux in a diagnostic text file. These requirements should be checked before automating the wizard.


## Native Project Tree inspection

MCP tool: `dialux_inspect_project_tree`.

Select `ProjectTreeTool` first. The tool reads the current `FilterTreeListBox` ListItems and returns each item's visible label, AutomationId, enabled state and expansion toggle state. It also reports `filters_active` if DIALux displays that status. It does not change filters or expand nodes. The reader is a post-gesture confirmation aid, not a coordinate/geometry reader and not a complete project inventory when groups are collapsed or filters are active.


MCP tool: `dialux_inspect_import_menu` reads the visible child MenuItems under File > Import. It is a discovery action only. It does not select IFC or open the import wizard. The wizard should be mapped on the disposable copy one dialog at a time; the Finish/commit action must not be invoked until the selected IFC files, processing method and reflectance options have been checked.


MCP tool: `dialux_inspect_active_luminaire` reads the expanded LuminaireArrangementTool active-luminaire and Photometric data panels. It returns the text identity and visible values for LuminaireIndex, LuminaireLabel, TotalLuminaireFlux_1, Load_1 and LightEfficiency_1, plus the selected equipment name if the ComboBox selection is exposed. The source UIA capture labels this section “Active luminaire”, so the result describes the active/catalog definition. It is not an instance-placement read-back and must not be used as proof of scene insertion.


## Native report Save as menu inspection

MCP tool: `dialux_inspect_report_save_menu`.

It requires `OutputTreeTool` to be selected, the report viewer class `StiWpfViewerControl`, an enabled `ButtonPrintDocument`, and a unique `MenuSaveAs` Menu with one child MenuItem containing the visible text `Save as...`. It expands that MenuItem where supported and returns its visible descendant MenuItems. This is discovery only: no export format is selected, no save dialog is opened and no file is written. The next owner-provided evidence needed is the returned options plus a read-only UIA dump after selecting the PDF option on a disposable copy (do not click Save yet).
