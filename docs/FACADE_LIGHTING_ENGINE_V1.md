# Facade Lighting Engine — Merge-Ready Implementation

Implementation baseline: `main` at `871a1ca2fec460e0e9a1a7cad815304bcf3423d1`; this document is updated by the four-stage facade workflow branch.

## Capability status

| Capability | Status | What the code actually does |
|---|---|---|
| Hotspot detection | Implemented screening | Local maxima must exceed both global-average and neighbourhood-prominence thresholds. Coordinates and ratios are returned. This is not a glare/scalloping standard. |
| Wall washer / grazing / floodlight | Photometry-driven | Each type uses its own supplied IES distribution, aiming vector, mounting coordinates and measured beam summary. The type label does not fabricate an optic. |
| Linear lighting | Implemented layout analysis | Uses explicit individual fixture coordinates and reports spacing and spacing variation. Quantity does not generate a row of fixtures. |
| RGB facade preview | Implemented, approximate | Relative additive sRGB preview weighted by calculated photopic lux at each facade grid point. It is visual guidance, not spectral/colorimetric rendering. |
| RGB native luminaire data | Implemented GLDF export | Creates an offline GLDF package with three measured channel photometries and three measured spectral power-distribution files. No spectra are synthesized. |
| Native DIALux workflow | Partial, file exchange + guarded UIA | Validates IFC/GLDF handoff, opens a hash-verified working copy, selects captured allow-listed tabs, arms observed SpaceTool/LuminaireArrangementTool commands, and renders the OutputTree report preview. Draw/place still requires a separate viewport gesture; no object creation is claimed. PDF saving is manual and calculation success/results remain unverified. |
| Facade row proposal | Implemented, external | Generates explicit facade fixture coordinates and aim points from user-supplied facade dimensions, count, setback, mounting height, aim height and real Type-C IES photometry; evaluates the proposal with the external facade grid engine. |
| Facade aim optimization | Implemented, external and bounded | Deterministic coordinate search changes aim points only against explicit average-lux, U0 and hotspot targets. Fixture positions, count, type and photometry remain fixed. It does not edit the DIALux scene or guarantee a global optimum. |

## 1. Hotspot detection

`calculate_facade_grid` accepts:
- `hotspot_threshold_ratio` (default 1.8 × facade-grid average)
- `hotspot_local_prominence_ratio` (default 1.25 × local-neighbour mean)

The engine flags local maxima only when both thresholds are satisfied. The result includes:
- `hotspot_count`
- `hotspot_points` with X/Z, lux, global peak-to-average and local prominence
- a `hotspot` boolean on each grid point

This is a configurable screening method. It does not certify glare, scalloping, visual comfort or a lighting standard.

## 2. Wall washer, grazing, floodlight and linear

All four intent labels are supported. The actual distribution always comes from the supplied IES Type-C photometry; no generic beam is substituted.

Per-fixture output includes:
- measured peak mean candela
- peak vertical angle
- vertical half-peak span
- horizontal C-plane coverage/count
- C0/C180 asymmetry ratio when both measured planes exist

Per-type output includes fixture count, average/minimum/maximum vertical contribution, U0 and source photometry references. Linear fixtures additionally report their actual mounting positions, mean spacing and spacing coefficient of variation.

**Important:** mounting and aiming are explicit coordinates. A `quantity` value scales one fixture's contribution; it does not create multiple positions. A linear row must contain one fixture record per actual mounting point.



## 2.1 Facade layout proposal (external)

MCP tool: `design_propose_facade_layout`.

Inputs include facade width/height/origin/azimuth/grid spacing, a real Type-C IES file,
luminaire intent label, count, positive exterior setback, mounting height, target height,
margin, dimming and maintenance factor. The tool creates one evenly spaced row along the
facade width. Each fixture is aimed at the facade plane at its own lateral coordinate and
the requested common target height. It returns explicit position/aim coordinates plus the
external vertical-lux grid metrics and warnings.

This is a starting proposal, not an optimum, not a native DIALux layout and not a
standards-compliance result. The user must validate facade orientation and IES C0
convention, obstructions, spill, reflectance, and the selected fixture's real mounting
conditions before design acceptance.

## 2.2 Bounded facade aim optimization (external)

MCP tool: `design_optimize_facade`.

The optimizer accepts explicit fixture positions/aim points and at least one target:
- target average vertical illuminance (lux), with an allowed relative tolerance;
- minimum vertical uniformity U0;
- maximum hotspot count.

It searches a bounded set of aim-point shifts in the facade's local width/height axes,
shrinking the step size over a limited number of iterations. The returned history includes
initial/final metrics, target checks, evaluation count and the proposed aim points.

Only aim points are adjusted. It does not move luminaires, change quantity, choose a
photometry file, vary dimming, or run DIALux. If targets are not met, the output reports
that honestly rather than fabricating a successful design.

## 3. RGB facade preview and measured RGB luminaire package

### Approximate facade preview

When every fixture has an `rgb_hex`, the result includes `rgb_preview_grid`. It combines fixture RGB command values using their calculated photopic-lux contributions and returns a relative sRGB preview.

It is deliberately not described as colorimetry: RGB codes plus IES candela tables do not describe the emitted spectral power distribution (SPD), surface reflectance, or camera/display response.

### Native RGB luminaire package

MCP tool: `facade_build_rgb_gldf`.

It requires exactly three channels (Red, Green, Blue), each with:
- a real local `.ies` or `.ldt` photometry file
- a measured SPD text file with wavelength/intensity pairs
- a rated channel luminous flux

The builder creates a `.gldf` ZIP container containing `product.xml`, local photometry and local spectrum files. It validates ZIP layout, XML well-formedness, file references and channel references. It does not currently perform official GLDF XSD validation or a DIALux import test; those remain integration checks.

Example tool arguments:

```json
{
  "output_path": "C:/Lighting/Exports/rgb-wallwasher.gldf",
  "manufacturer": "Manufacturer name from the supplied product",
  "product_number": "PRODUCT-001",
  "product_name": "RGB Wall Washer",
  "rated_input_power_w": 90,
  "channels": [
    {
      "name": "Red",
      "photometry_path": "C:/Lighting/R.ies",
      "spectrum_path": "C:/Lighting/R.txt",
      "rated_luminous_flux_lm": 300
    },
    {
      "name": "Green",
      "photometry_path": "C:/Lighting/G.ies",
      "spectrum_path": "C:/Lighting/G.txt",
      "rated_luminous_flux_lm": 450
    },
    {
      "name": "Blue",
      "photometry_path": "C:/Lighting/B.ies",
      "spectrum_path": "C:/Lighting/B.txt",
      "rated_luminous_flux_lm": 100
    }
  ]
}
```

Do not use guessed or synthetic SPDs for a real product. The three channel photometries and spectra must correspond to the actual fixture/channel data.

## 3.1 Captured native command arming (partial)

MCP tool: `dialux_invoke_tool_action`.

The command allow-list is intentionally narrow and pairs each action ID with its captured tool tab:

| Tool tab | Permitted command IDs |
|---|---|
| `LuminaireArrangementTool` | `aid_DrawRectangle`, `aid_DrawPolygon`, `aid_DrawCircle`, `aid_DrawLine`, `aid_DrawPoint` |
| `SpaceTool` | `aid_AddRectangleContour`, `aid_AddCircleContour`, `aid_AddPolygonContour` |
| `OutputTreeTool` | `aid_RenderProjectDocument` |

Before invoking a command, the local bridge verifies:
- DIALux evo 14.1 executable file version `5.14.1.2`;
- exactly one targeted DIALux process;
- the exact active `.evo` path is a file below `DIALUX_AI_WORKSPACE/working-copies`;
- the requested tab is present, enabled and already selected;
- the requested action is one unique enabled descendant Button with InvokePattern;
- `DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1` is set in the local process environment.

**Important boundary:** the SpaceTool and LuminaireArrangementTool commands only arm DIALux's drawing/placement mode. A separate user gesture in the opaque 3D viewport is still required to define the contour/placement. The bridge neither guesses screen coordinates nor claims that a Space or luminaire was created. Verify the resulting element in the DIALux Project Tree and inspect its actual position/type before saving.

For `aid_RenderProjectDocument`, the bridge checks that the native report viewer (`StiWpfViewerControl`) and an enabled `ButtonPrintDocument` are present after invoking the render command. It does not click Print, save a PDF, or export IFC. The user can save the report manually and pass the PDF to `dialux_read_native_report`.

## 4. Native DIALux bridge

### Supported preparation path

MCP tools:
- `dialux_prepare_import_handoff`: validates an IFC file and any GLDF packages, then writes a JSON checklist.
- `dialux_open_working_copy`: opens a copy of an existing `.evo` project through the repository's allow-listed Windows UI Automation bridge. It requires `user_confirmed=true`.
- `dialux_select_mode`: selects an allow-listed DIALux mode after confirmation.
- `dialux_select_tool`: selects one of the owner-captured tool tabs by exact AutomationId, requiring a unique enabled TabItem and selected-state read-back. This changes session UI context only; it does not edit project data.
- `dialux_invoke_tool_action`: invokes an exact owner-captured draw/space/report command only under its selected parent tool and a local opt-in. Geometry commands only arm DIALux's draw mode; viewport gesture/object verification is not automated.
- `dialux_inspect_project_tree`: reads visible tree nodes after ProjectTreeTool is selected; filters/collapsed groups limit completeness.
- `dialux_inspect_active_luminaire`: reads visible active-luminaire identity and technical metadata from LuminaireArrangementTool; it does not identify a placed instance.
- `dialux_inspect_import_menu`: expands File > Import and lists options without starting an import.
- `dialux_inspect_report_save_menu`: expands the native OutputMode report `Save as...` menu and reads visible export formats; it does not open a save dialog or write a file.
- `dialux_ui_status`: reads process/window status from the current interactive Windows session.
- `dialux_ui_dump`: captures a bounded, read-only UI control tree so a Calculate-button action can be designed from the exact installed build rather than guessed.
- `dialux_read_native_report`: parses a PDF exported by DIALux evo and preserves native-report provenance.
- `dialux_launch`: launches a supplied executable after confirmation, but does not open a project or run a calculation.

The supported handoff sequence is:
1. Import the IFC building model in DIALux evo.
2. Import the GLDF RGB luminaire package into the luminaire workflow.
3. Place luminaires and set actual mounting/aiming.
4. Run the calculation in DIALux evo.
5. Export the native DIALux report and lighting model IFC.
6. Return the exports for report parsing and independent verification.

### What remains unautomated

- Importing IFC/GLDF into an already-running DIALux session
- Native creation of calculation surfaces or spaces
- Inserting, moving, rotating or aiming luminaires in the DIALux 3D scene
- Verifying that the native calculation completed successfully or reading native result values directly
- Automatic rendering and native PDF/IFC report export

The UIA script has no generic click action. It supports bounded read-only inspection, allow-listed mode/tool-tab selection, disposable-copy opening, guarded catalog-file submission and an opt-in calculation-button action. The calculation action verifies the exact executable build, exact active document path inside the workspace working-copies folder, unique enabled `CommonCalculationButton`, and observes a bounded enabled-state lifecycle. A disabled-to-enabled cycle is not proof of successful calculation; a native report/result read-back is still required. CI cannot prove integration with the user's licensed interactive desktop.

The repository has not established a supported public calculation API. Use the official IFC/GLDF file-exchange workflow rather than reverse-engineering private assemblies.

## 5. MCP capability names

| Tool | Status | Notes |
|---|---|---|
| `design_calculate_facade` | partial | External direct vertical illuminance, not native DIALux |
| `facade_build_rgb_gldf` | implemented | Requires real photometry + measured SPD for R/G/B |
| `dialux_prepare_import_handoff` | implemented | IFC + GLDF validation and handoff manifest |
| `dialux_open_working_copy` | partial | Local interactive Windows session only |
| `dialux_select_mode` | partial | View/mode selection only |
| `dialux_invoke_tool_action` | partial | Arms captured Space/LuminaireArrangement commands or renders OutputTree report preview; does not place geometry or save a PDF |
| `dialux_select_tool` | partial | Exact allow-listed captured tool-tab selection with unique-match and selected-state checks |
| `dialux_ui_status` | partial | Read-only local UI/process status |
| `dialux_ui_dump` | partial | Bounded read-only control-tree capture for local UIA discovery |
| `dialux_read_native_report` | implemented | Read-back of user-exported native DIALux PDF |
| `dialux_run_calculation` | partial | Opt-in trigger with exact build/path/button prechecks and bounded button lifecycle observation; native completion/results still unverified |
| `dialux_invoke_tool_action` | partial | Exact tool/action pair, selected tab, unique enabled button and workspace-copy path prechecks; draw/place still requires viewport input |
| `design_propose_facade_layout` | implemented | Generates explicit facade position/aim proposals and an external vertical-lux evaluation |
| `design_optimize_facade` | implemented | Bounded external aim-point search against average-lux, U0 and hotspot targets; does not change DIALux |

## 6. Verification

The repository CI runs:
- `python -m ruff check scripts src tests/unit`
- `python -m pytest -q`

Unit tests cover hotspot detection, photometry-derived type analysis, RGB preview, GLDF container creation/reference validation, IFC handoff validation and confirmation gates.

A passing CI run proves the Python code and synthetic fixtures pass. It does **not** prove:
- official GLDF XSD acceptance
- import into the user's installed DIALux build
- successful native calculation
- matching native DIALux results

Before using this for a real facade design, validate with vendor asymmetric wall-washer IES/LDT data, vendor channel SPDs, a DIALux import test and a native report/IFC read-back.

## Official format references

- DIALux GLDF multi-channel light sources and custom spectra: https://gldf.io/docs/tools-dev/dialux/
- GLDF RGB channel and spectrum references: https://gldf.io/docs/structure/light-sources/
- GLDF spectrum file structure: https://gldf.io/docs/structure/spectrums/
- DIALux IFC import/export and GLDF file exchange context: https://evo.support-en.dial.de/support/solutions/articles/9000073195-stf-data-exchange


## 7. Merge readiness

- Working branch: `feature/facade-lighting-merge-ready-v2`
- Target: `main`
- The branch was created from the current `main` tip after the earlier feature work had already landed there. It is not based on an older feature branch.
- The current compare check reports `behind_by = 0`; no main commits need to be merged into this branch before review.
- Keep the PR as the review gate. Do not merge until the latest PR head has green Windows CI and the owner has reviewed the capability limitations.
- A squash merge is preferred to keep the 40+ small file-edit commits out of the mainline history.
