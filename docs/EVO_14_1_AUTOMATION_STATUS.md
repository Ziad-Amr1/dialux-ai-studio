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
| Place and aim luminaires in DIALux | Not implemented: 3D viewport geometry interactions remain unverified |
| Invoke native DIALux calculation | Partial: opt-in trigger checks exact build, active project path under the workspace working-copies folder, and a unique enabled button; observes button lifecycle only |
| Verify native calculation completion/results | Not implemented: native PDF export/read-back is still required for result evidence |
| Export native results and lighting IFC automatically | Not implemented |
| Optimization loop against native results | Not implemented |
| End-to-end acceptance on DIALux 5.14.1.2 | Pending local interactive test |

## Why native automation is still gated

The installed build and owner-provided UIA trees for DIALux evo 14.1 build 5.14.1.2 are known. The captures identify the visible tool panels, their AutomationIds, enabled states and supported patterns. They do not prove the effect of geometry actions or that the Calculate button finishes a calculation. The current CI runner does not have the user's licensed DIALux desktop. A successful Python test cannot prove a live DIALux UI action.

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

The UI dump is read-only. It does not click, import, save, export or calculate. A separate allow-listed `select-tool` action now selects one captured tool tab and verifies its selected state; it does not change project data. The opt-in `calculate` action is available only after strict process/build/workspace path checks and one unique enabled calculation button are verified. It observes a possible disabled-to-enabled button cycle, but that cycle is not proof of successful completion or valid native results. Do not enable it on a production project.

## Acceptance gates for native calculation

A version-specific calculation workflow is not considered complete until all of these pass on a disposable local project:

1. Detect DIALux process and exact executable build.
2. Import a test IFC and verify the imported building/room structure.
3. Verify imported surface reflectance in the DIALux UI or supported export.
4. Import a known test luminaire and verify its photometry identity.
5. Select the `LuminaireArrangementTool` tab and verify the selected state without changing project data.
6. Determine whether the 3D viewport exposes a supported, stable geometry-selection/drawing surface; until proven, do not automate placement/aiming.
7. On a disposable copy only, opt in to `dialux_run_calculation`, confirm the active document path is inside the workspace working-copies folder, and record the observed button lifecycle.
8. Manually verify that the native calculation finished, export a native PDF report, and parse the report to verify project/building/result values.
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
3. **Native calculation — partial:** `dialux_run_calculation` requires the local `DIALUX_AI_ALLOW_CALCULATION=1` opt-in, exact executable version, exactly one process, the full active document path inside `DIALUX_AI_WORKSPACE/working-copies`, and one uniquely identified enabled `CommonCalculationButton`. It observes the button's enabled-state lifecycle for a bounded interval and always reports `completion_verified=false`.
4. **Iteration — external implementation:** `design_optimize_facade` runs a bounded aim-point coordinate search against explicit external average-lux, uniformity and hotspot targets. It changes aim points only in the returned proposal, not in DIALux.

Still not proven: native geometry placement/aiming, calculation success, native result read-back without a user-exported PDF, and automatic native report export. These remain release gates, not presumed capabilities.
