# Security and Execution Policy

## Default behavior

The same policy runs inside `dialux_mcp.handlers.dispatch`, so MCP calls and
`dialux-ai call` cannot choose different authorization rules.

- **Read-only tools:** automatic.
- **Session-only UI selection:** mode and captured tool-tab selection are automatic; they change the active UI context, not project data. Tool tabs are selected only by exact allow-listed AutomationIds and must be uniquely found and read back as selected.
- **Native Project Tree read-back:** automatic read-only operation after the captured `ProjectTreeTool` is selected; returns visible nodes only and reports active filters without clearing them or expanding groups.
- **File > Import menu inspection:** expands the File and Import menus and reads the visible import options. It never selects an option, opens a file or commits an import.
- **Active luminaire inspection:** reads values from the selected LuminaireArrangementTool's active/catalog luminaire panel; it does not edit values or claim that a fixture instance is in the scene.
- **Report Save as menu inspection:** requires the selected OutputTreeTool, a confirmed native report viewer and enabled Print button, then checks the OutputMode report viewer and expands the `MenuSaveAs` / `Save as...` menu at DIALux window scope to list visible formats. It does not select a format, open a save dialog or write a file.
- **Native UI command arming:** denied unless `DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1`; additionally requires DIALux evo 14.1 build 5.14.1.2, one process, a full active-document path inside `DIALUX_AI_WORKSPACE/working-copies`, the intended tab already selected, and one unique enabled allow-listed descendant button. The calculation watcher also reads the documented `CalculationCommandText` transition to “Cancel calculation” while running; this does not verify success. Draw commands only arm an interaction mode; they do not place geometry or verify a created object. The report command renders a preview and checks viewer/Print readiness; it does not save a PDF.
- **Working-copy creation/opening:** automatic after `DIALUX_AI_WORKSPACE` is configured. The source is copied; the destination must remain inside the workspace.
- **Generated files:** automatic only when the destination is a new file inside the workspace. Existing files are never overwritten.
- **Lighting plans:** external JSON files, written only as new files inside the workspace.
- **Facade layout and optimization:** external proposals only. The optimizer changes aim points in its external result; it does not modify the native DIALux scene.
- **Native calculation:** denied unless `DIALUX_AI_ALLOW_CALCULATION=1`; requires build 5.14.1.2, an exact active-document path inside `DIALUX_AI_WORKSPACE/working-copies`, and one uniquely identified enabled calculation button. A disabled-to-enabled button cycle is only a UI lifecycle signal; calculation success and native result values are not verified.
- **Native project writes:** still unavailable; planned handlers return `CAPABILITY_UNSUPPORTED`.
- **Persistent application actions:** DIALux launch and global luminaire-catalog import are denied by default. They require a deliberate local environment opt-in; no per-call `user_confirmed` boolean is accepted from the AI.

## Configure the workspace

Use a dedicated scratch folder, not the folder containing original projects:

```powershell
$env:DIALUX_AI_WORKSPACE = "D:\\DIALux-AI-Workspace"
```

Generated GLDF packages, import handoff manifests, and copied EVO projects must be created
inside this directory. The policy resolves paths before checking containment, so `..`
segments and existing symlinked parent directories do not bypass the workspace boundary.
New outputs only are accepted; overwriting an existing file is denied.

## Optional persistent actions

These are intentionally separate from normal workspace automation:

```powershell
$env:DIALUX_AI_ALLOW_LAUNCH = "1"
$env:DIALUX_AI_ALLOW_CATALOG_IMPORT = "1"
$env:DIALUX_AI_ALLOW_CALCULATION = "1"
$env:DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS = "1"
```

Only set the relevant variable when you intentionally want that action enabled for the current process environment. Native UI actions are armed only on disposable workspace copies; the viewport gesture remains a separate user action. Luminaire import modifies the DIALux
application catalog, not just the disposable EVO project. If multiple DIALux instances are
running, import requires an explicit `process_id`; it never silently picks the first one.

## Additional safeguards

- The original-project override has been removed. A source project may be read as the input
  to create a copy, but the UI bridge starts only the copied file inside the workspace.
- The import dialog button is located by a scoped button-control fallback if its legacy
  AutomationId is unavailable. The result records `ui_language: assumed-en` because menu
  names are still English-first.
- Native UI command IDs are paired to exact parent tool IDs in the Python and PowerShell allow-lists. No free-form AutomationId invocation is exposed.
- The command bridge does not send mouse clicks or guessed coordinates into the opaque 3D viewport.
- A closed import dialog is not evidence that DIALux accepted a luminaire.
- File outputs are confined and non-overwriting, but there is not yet a general backup,
  rollback, dry-run diff, or tamper-evident audit log.
- No DIALux project is opened, edited, imported, saved, or calculated in CI.
- No undocumented APIs, reflection, injection, licence bypasses, or desktop/session
  isolation workarounds are used.

## Transport and data

- The MCP server uses stdio; it does not configure a network listener.
- There is no generic shell, eval, or arbitrary script-execution tool.
- Never commit credentials, personal project files, DIALux binaries, or manufacturer
  photometry. Review project titles, file paths, and UI element names before sharing logs.
