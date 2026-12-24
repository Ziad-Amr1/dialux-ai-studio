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
| Place and aim luminaires in DIALux | Not implemented |
| Run native DIALux calculation | Not implemented |
| Export native results and lighting IFC automatically | Not implemented |
| Optimization loop against native results | Not implemented |
| End-to-end acceptance on DIALux 5.14.1.2 | Pending local interactive test |

## Why native automation is still gated

The installed build is known from the machine inventory, but this repository has not captured a live UI Automation tree from a running 5.14.1.2 window. The current CI runner does not have the user's licensed DIALux desktop. A successful Python test cannot prove a DIALux UI action.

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

The UI dump is read-only. It does not click, import, save, export or calculate. Once the exact controls are visible, the next implementation can add narrowly allow-listed actions with unique-control checks, confirmation gates, result read-back and failure handling.

## Acceptance gates for native calculation

A version-specific calculation workflow is not considered complete until all of these pass on a disposable local project:

1. Detect DIALux process and exact executable build.
2. Import a test IFC and verify the imported building/room structure.
3. Verify imported surface reflectance in the DIALux UI or supported export.
4. Import a known test luminaire and verify its photometry identity.
5. Place one fixture on a known reference position and read back its position/aim.
6. Trigger one calculation and wait for a completed state (not merely a button click).
7. Export a native PDF report and verify its project/building/result values.
8. Compare a small reference calculation and document tolerances.
9. Repeat on a copy, interrupt a calculation, and verify that failure handling leaves the source untouched.

Passing CI covers the parser, handlers and pure-Python tests. It does not satisfy the local DIALux acceptance gates above.
