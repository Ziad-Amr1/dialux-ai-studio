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
| UI Automation client | `dialux_uia/client.py` allows status/version/modes/dump/select-mode/select-tool/open-copy/import/calculate | Implemented; live writes still gated |
| PowerShell UI driver | `scripts/dialux_ui.ps1` supports status/version/modes/dump/select-mode/select-tool/open-copy/import-luminaire/calculate | Implemented; local runtime action verification pending |
| Exterior proposal/calculation | `layout.py`, `calculation.py`, `facade.py` | External layout, calculation, facade proposals and bounded aiming optimization |
| Native DIALux writes | Registry entries are planned and return `CAPABILITY_UNSUPPORTED` | Not implemented |
| Native calculation | Opt-in button invocation on an exact-path-verified workspace copy; observes a possible disabled-to-enabled UI lifecycle | Partial; calculation success and native result values remain unverified |
| Luminaire insertion/aiming | Tool tabs can be selected; no verified geometry placement or aiming in the opaque 3D viewport | Not implemented natively |
| Calculation surface creation | No verified native surface creation handler | Not implemented |
| Save/export automation | User-supplied native PDF reports can be parsed; no verified automatic native export/save | Not implemented natively |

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

The repository can submit a supported local IES/LDT/GLDF/ULD photometry file through the
native File > Import dialog (when catalog-import opt-in is enabled), prepare external calculations from verified
IES photometry, and calculate a vertical facade grid. The import action only confirms that the file dialog closed; it does not prove that DIALux
accepted the photometry. The repository cannot yet create native DIALux calculation surfaces,
place/aim luminaires in the active project, verify native calculation completion/results, or export native reports automatically. The opt-in calculation action currently verifies preconditions and observes only the button's enabled-state lifecycle. The current UIA bridge has no geometry-selection or viewport-drawing action. The execution policy removes per-call confirmation booleans for ordinary actions, confines generated files to a configured workspace, and keeps persistent catalog import/launch opt-in.

Adding MCP registration does not solve the observed viewport limitation (no UIA drag/drop or
geometry patterns). A local, version-specific interactive test is still required before adding
native write actions.

## Verification required on the user's Windows workstation

1. Install the SDK: `python -m pip install "mcp>=2,<3" jsonschema defusedxml`.
2. Start the server from the repository root: `python scripts/run_dialux_mcp.py`.
3. Connect an MCP client over stdio and confirm the tool list matches the executable inventory.
4. Invoke `dialux_list_capabilities`; confirm native write tools remain planned.
5. On a disposable DIALux project only, verify status, version, dump, mode selection, tool-tab selection, working-copy path checks, and the calculation button lifecycle against the installed DIALux build. The calculation flag must remain off until the owner intentionally enables it.
6. Do not enable native project writes until each action has a unique control map,
   preconditions, post-action read-back and rollback evidence.

## Safety boundary

No DIALux project was opened, edited, imported, saved, or calculated by this repository change.
No private DIALux API, reflection, injection, or undocumented IPC was added.


## Latest implementation update — four-stage workflow audit

Based on `main` at `871a1ca2fec460e0e9a1a7cad815304bcf3423d1` and the owner-provided DIALux evo 14.1 UIA captures:

| Stage | New code capability | Truthful state |
|---|---|---|
| 1. Native UI control | `dialux_select_tool` selects one of the captured tool tabs by exact allow-listed AutomationId, requires a unique enabled TabItem and reads back `IsSelected`. | Session UI selection is implemented. Geometry placement inside the 3D viewport is still blocked: the viewport is not exposed as a verified geometry control. |
| 2. Facade workflow | `design_propose_facade_layout` creates explicit positions/aim points from user-supplied dimensions, IES photometry, count, setback and target height; it also runs the external vertical-grid estimator. | External proposal + estimate implemented. No native placement is performed. |
| 3. Native calculation | `dialux_run_calculation` verifies build 5.14.1.2, exact active project path inside the workspace working-copies folder, one unique enabled Calculate button, then observes enabled-state changes for a bounded period. | Partial. A button state cycle is not proof of successful calculation. Native result read-back still requires a user-exported PDF. |
| 4. Iteration | `design_optimize_facade` runs bounded coordinate search over aim points and compares external average lux, U0 and hotspot targets. | External iteration implemented. Native calculate → read native results → edit native scene loop is not implemented. |

The facade optimizer leaves luminaire mounting coordinates, quantity, type and photometry unchanged. Its scope is only aim-point adjustment in an external proposal. All native geometry write, native save and native export handlers remain unavailable.
