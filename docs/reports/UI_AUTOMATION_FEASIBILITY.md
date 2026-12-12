# UI Automation Feasibility

Date: 2026-12-13 · Workstream 3. Labels: **[OBS]** observed, **[CLAIM]** third-party, **[HYP]** hypothesis, **[BLOCKED]** could not be tested.

## 1. What could and could not be tested
DIALux was **not running** and I did not launch it (launching a licensed GUI that may show login/licence dialogs, and opening projects, needs the user's go-ahead and a disposable project). Therefore **no UIA tree of DIALux has been observed**. Everything about DIALux's accessibility below is inference or third-party claim.

| Question | Result | Status |
|---|---|---|
| Detect a running DIALux process | `Get-Process -Name DIALux_x64`/`dialux` → none running; detection script returns `NOT_RUNNING` | Script path **verified**; positive detection **[BLOCKED]** |
| Process / executables | `DIALux.exe` and `DIALux_x64.exe` (both 5.14.1.2), `DIALuxLayoutEditor.exe` | [OBS] |
| Framework | .NET 8 + `Microsoft.WindowsDesktop.App` (WPF) per `DIALux_x64.runtimeconfig.json`; ~54 `StringResources.*.xaml` UI resource dictionaries ship with the app | [OBS] |
| Main window identification | Needs a running instance | [BLOCKED] |
| UIA tree | Needs a running instance | [BLOCKED] |
| Open a project via OS file association | Registry: `.evo` → `Dial.Dialux.Document`; `shell\open\command` = `"…\DIALux.exe" "%1"` | [OBS] registered; actual behaviour untested |
| Menus / import/export commands | UI strings exist: "Load STF file", "Save STF file", `_STF file...`, `_IFC file...`, "Load plan", "Export to new file" (plans), report export strings | [OBS, resources only] |

## 2. Why UIA is plausible for WPF [HYP, general platform knowledge]
WPF controls expose UIA providers by default; `AutomationProperties.AutomationId` is available only if the vendor set it, otherwise `Name`/`ClassName`/type must be used. Custom-drawn controls (3D viewport, OpenGL render window — the resources mention OpenGL rendering) are usually opaque to UIA. Data in custom grids may be virtualised. DIALux's windows contain a 3D/2D viewport which is **not** accessible via UIA.

## 3. Third-party evidence [CLAIM]
`rafaelcruzmartins/mcp-dialux` reports working UIA automation on evo 14 (5.14.0.5, Portuguese UI) using AutomationId/name/type, conditional waits and read-back verification for: open, new, save-as, STF import, IFC import, room edits, calculation, PDF export. Not verified by us; locale-specific (UI language affects `Name`-based lookups); version-specific (5.14.0.5 vs our 5.14.1.2).

## 4. Capability expectations (before testing)
| Capability | Expectation | Confidence | Verify by |
|---|---|---|---|
| Detect process, main window, title (shows project name/dirty flag?) | Yes (Win32 + UIA) | High | E-002 |
| Dump UIA tree of chrome (menus, ribbon, dialogs) | Likely | Medium | E-002 |
| Read visible state (room list, properties panel values) | Partly | Medium | E-002/E-003 |
| Navigate menus, handle open/save/import file dialogs | Likely (standard Win32/WPF dialogs) | Medium | E-003 |
| Import STF/IFC/DWG via wizard | Likely, wizard pages must be mapped | Medium | E-004 |
| Read calculation results from UI | Poor via UIA for 3D views; better through exported report | Low–Med | E-005 |
| Locale independence | Weak unless AutomationIds exist | Unknown | E-002 |
| Unattended/headless | No — needs interactive desktop session; this agent's shell session could not see windows (see §5) | High | — |

## 5. Tooling checks performed
- `scripts/uia_dump.ps1` (new, **read-only**: reads Name/ControlType/AutomationId/ClassName/patterns only; never invokes patterns or sends input).
- Run result with DIALux absent: prints `NOT_RUNNING`, exit 2 **[verified]**.
- Self-test of the tree walk on other apps (`explorer`, Notepad): returned 0 top-level windows in this agent shell session, so the **walk logic itself is not verified**. Likely cause: the tooling shell runs outside the interactive desktop session ([HYP]). *Side effect to disclose:* I started a Notepad instance for that test and then ran `Stop-Process -Name notepad`, which would also have closed any pre-existing Notepad window.
- Therefore the UIA experiment must be run **by the user in their interactive session** (or via a harness proven to see the desktop).

## 6. Risks specific to UIA
Locale and version fragility, modal dialogs (login, licence, update, "unlock non-members"), focus stealing, long calculations needing condition waits, no CI possibility, and — per the licence — undefined but non-prohibited status (see `LICENSING_INVESTIGATION.md`; UIA drives the normal UI of a licensed user).

## 7. Proposed read-only experiment E-002 (needs user action)
1. User creates a **disposable** project in DIALux, saves it as `scratch_phase1.evo` in a scratch folder.
2. With DIALux open on that project, user runs `powershell -NoProfile -File scripts\uia_dump.ps1 -MaxDepth 5 -OutFile artifacts\uia_idle.txt` in an interactive PowerShell.
3. Review output (it contains window titles/paths) before sharing. Success = main window found, menu items and project-tree names present, and a count of nodes with non-empty `AutomationId`.
4. Optional E-003: launch via `DIALux_x64.exe "scratch_phase1.evo"` from a closed state and record behaviour/dialogs.
No input is sent by these steps.
