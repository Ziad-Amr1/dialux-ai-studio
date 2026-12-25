# Action & Control Capability Matrix

**Audit baseline:** `main` at `6dca717db1374379096da37d92844b7c220a48bb`  
**Scope:** repository code and tests; no local DIALux runtime was available to this audit.  
**Rule:** source implementation and unit tests do not prove an action works against DIALux evo.

## Summary

| Layer | Repository evidence | Status |
|---|---|---|
| Handler registry | `src/mcp-server/dialux_mcp/handlers.py` | Implemented in-process registry |
| MCP protocol server | No runnable MCP server entry point was present | Added in this branch; stdio transport |
| MCP tool schemas | No per-tool MCP input schemas were present | Added in this branch |
| UI Automation client | `dialux_uia/client.py` allows status/version/modes/dump/select-mode/open-copy | Implemented; local runtime unverified |
| PowerShell UI driver | `scripts/dialux_ui.ps1` supports the same six actions | Implemented; local runtime unverified |
| Exterior proposal/calculation | `layout.py`, `calculation.py`, `facade.py` | External proposal/calculation only |
| Native DIALux writes | Registry entries are planned and return `CAPABILITY_UNSUPPORTED` | Not implemented |
| Native calculation | No verified trigger/progress/result read-back workflow | Not implemented |
| Luminaire insertion/aiming | No verified placement handler | Not implemented |
| Calculation surface creation | No verified native surface creation handler | Not implemented |
| Save/export automation | No verified native write/export sequence | Not implemented |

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
| `dialux_import_luminaire_file` | partial | Submits a local photometry file through File > Import when catalog-import opt-in is enabled; placement is not included |
| `dialux_ui_status` | partial | Reads UI/process status |
| `dialux_launch` | partial | Launches an explicitly supplied executable only when launch opt-in is enabled |
| `dialux_read_native_report` | implemented | Reads a user-supplied DIALux PDF report |
| `dialux_ui_dump` | partial | Reads a bounded UI Automation tree |
| `design_propose_layout` | implemented | Produces a placement proposal; no DIALux writes |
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
- `dialux_run_calculation`
- `design_apply_proposal`
- `dialux_restore_backup`

## Important limitations for the exterior project

The repository can submit a supported local IES/LDT/GLDF/ULD photometry file through the
native File > Import dialog (when catalog-import opt-in is enabled), prepare external calculations from verified
IES photometry, and calculate a vertical facade grid. The import action only confirms that the file dialog closed; it does not prove that DIALux
accepted the photometry. The repository cannot yet create native DIALux calculation surfaces,
place/aim luminaires in the active project, run the native calculation, or export/read back
native results automatically. The current UIA bridge has no geometry-selection or viewport-drawing action. The execution policy removes per-call confirmation booleans for ordinary actions, confines generated files to a configured workspace, and keeps persistent catalog import/launch opt-in.

Adding MCP registration does not solve the observed viewport limitation (no UIA drag/drop or
geometry patterns). A local, version-specific interactive test is still required before adding
native write actions.

## Verification required on the user's Windows workstation

1. Install the SDK: `python -m pip install "mcp>=2,<3" jsonschema defusedxml`.
2. Start the server from the repository root: `python scripts/run_dialux_mcp.py`.
3. Connect an MCP client over stdio and confirm the tool list matches the executable inventory.
4. Invoke `dialux_list_capabilities`; confirm native write tools remain planned.
5. On a disposable DIALux project only, verify status, version, dump, mode selection and
   open-copy behavior against the installed DIALux build.
6. Do not enable native project writes until each action has a unique control map,
   preconditions, post-action read-back and rollback evidence.

## Safety boundary

No DIALux project was opened, edited, imported, saved, or calculated by this repository change.
No private DIALux API, reflection, injection, or undocumented IPC was added.
