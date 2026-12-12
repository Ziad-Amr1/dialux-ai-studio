# Open-Source MCP Review

Date: 2026-12-13 · Method: **read-only**, via GitHub REST API and raw-file reads (README, file tree, selected source files). **Nothing was cloned, built or executed.** Claims below are **[CLAIM]** unless explicitly marked **[OBS]** (observed in the code that was read). Capability = *implemented in code that I read* vs. *advertised in README*; for most repos only the README and tree were read, so "implemented" is **not established**.

Discovery: GitHub search `dialux mcp` (2026-12-13). Five relevant repos found.

## Summary table
| Repo | Lang | Licence | Created / last push | Commits seen | Integration | Targeted build |
|---|---|---|---|---|---|---|
| [FaintGhost/go-dialux-mcp](https://github.com/FaintGhost/go-dialux-mcp) | Go + C# helpers | MIT | 2026-10-26 / 2026-10-26 | 54 (2 authors) | **Native**: startup hook + named pipe into dedicated `DIALux_x64.exe`; isolated vendor host loading installed DLLs; STF generation | evo 14, `5.14.0.6` |
| [wasssimrhorba-tech/Wassim_Dialux_MCP](https://github.com/wasssimrhorba-tech/Wassim_Dialux_MCP) | Go + C# | MIT (fork of above) | 2026-12-10 / 2026-12-11 | 3 | Same as upstream + 25 tools, release ZIP | `5.14.1.2` (**= our build**) |
| [rafaelcruzmartins/mcp-dialux](https://github.com/rafaelcruzmartins/mcp-dialux) | Python (FastMCP, pywinauto) | **none declared** | 2026-11-26 / 2026-12-03 | 22 | **UI Automation** (UIA, AutomationId, read-back verification) + STF/IFC import | `5.14.0.5`, Portuguese UI |
| [moisesbritez92/dialux-mcp](https://github.com/moisesbritez92/dialux-mcp) | Python (pywinauto) | **none declared** | 2026-06-03 (2 commits) | 2 | STF generation + UI automation | `5.13.0.9593`, Spanish UI |
| [MarcosCastanedaVentura/MCP_Dialux](https://github.com/MarcosCastanedaVentura/MCP_Dialux) and fork [giedriusjj-ops/MCP_Dialux](https://github.com/giedriusjj-ops/MCP_Dialux) | Python | MIT | 2026-10 / 2026-11-30 | ~54 | **File-only**: DWG/DXF → STF, standards lookup (UNE-EN 12464-1), no DIALux execution | n/a |

All are young (created Jun–Dec 2026), have ≤3 stars, no releases audited, no independent verification. Lineage **[CLAIM]**: `MCP_Dialux` (Python, STF) → `go-dialux-mcp` (Go port, adds native) → `Wassim_Dialux_MCP` (fork).

## 1. go-dialux-mcp (most relevant) — read: README, tree, `StartupHook.cs`, `SessionHost.cs`, `docs/dialux-automation-contract.md`
**Architecture [OBS]**: Go MCP server (official MCP Go SDK, stdio) + two .NET 8 helpers:
- `native-session/` *DialuxSessionBridge.dll* — loaded via the **.NET startup-hook mechanism** (`DOTNET_STARTUP_HOOKS` env var set only on the child process it launches). `StartupHook.Initialize()` activates only when the process is `DIALux_x64.exe`, starts a **named-pipe server** (`dialux-mcp-session-<pid>`, `CurrentUserOnly`, 8 MiB message cap, 2-minute timeout) and dispatches JSON requests onto the **WPF dispatcher thread**.
- `SessionHost.Execute` exposes generic reflection operations (`describe`, `get`, `set`, `invoke`, `construct`) over the app's live object graph (roots such as `project_manager`, `object_manager`, `view_manager`) with optional project transactions.
- `native/` *DialuxNativeHost.dll* — separate process loading installed DIALux assemblies (`Private=false`, references the local install) to import STF, assign IES photometry, run `LightSceneCalculator.StartCalculationAsync`, save `.evo`, read back, render via `IView.MakeScreenshot`.

**Advertised tools (19)** [CLAIM]: status, plan reading (DXF/DWG), STF create/read, IES inspection, estimate, standard lookup (user-supplied PDF), `dialux_prepare_native`, `read_native`, `render_native`, `session_start`, `session_call`.

**Implemented vs advertised**: README itself limits scope — photometry assignment supports only "two-type, vertical-down" layouts; STF yields dummy luminaires; doors/windows manual. These candid limits are credible [OBS from docs]. Behaviour on a real machine **not verified by us**.

**Strengths**: no UIA; honest limits; native calculation lifecycle documented; separation of Go server / .NET helpers; CurrentUserOnly pipe; tests for non-vendor parts.
**Concerns**:
1. **Legal**: README says analysis used a reverse-engineering tool and that "decompiled vendor source" exists privately; refers to a "confidential STF specification" (see `LICENSING_INVESTIGATION.md`).
2. **Security**: `session_call` is a generic reflection RPC (`invoke` any method, `set` any property) = a very wide attack surface for a prompt-injected agent; no per-operation allow-list or approval concept in what I read.
3. **Version coupling**: built for `5.14.0.6`; "Other DIALux versions require renewed compatibility work". Our installed build is `5.14.1.2`.
4. Go 1.25 + .NET 8 SDK toolchain; ODA File Converter for DWG; PDFium WASM.
5. Very new, no community validation.
**Reusable ideas (not code)**: startup-hook session model *if* legal clears it; separation of "isolated host" vs "live session"; explicit readiness/lifecycle checks (task state, not return values); provenance/hypothetical-input flags; bounded IPC; STF limitation list.

## 2. Wassim_Dialux_MCP — read: README only
Fork of #1. Claims 25 tools, "scoped reference run on a synthetic indoor room on build 5.14.1.2: native calculation, saved archive readback, live snapshot, false-colour rendering and native PDF export", brief validation, ranking by installed power, a Windows ZIP release. **Created 2026-12-10 with 3 commits; the claim is unverified and the release binary must not be run.** Same legal/security concerns inherited. Interesting only because it states the same build as ours; useful as a *hint* that the approach is mechanically possible on 5.14.1.2.

## 3. rafaelcruzmartins/mcp-dialux — read: README, tree
Python FastMCP; **UIA via pywinauto** by AutomationId/name/type (never coordinates), conditional waits, each action verified by reading the UI back, log of every UI action. Tools include `dialux_open/new/save_as`, `stf_generate` (STF 1.0.5), `dialux_import_stf`, `dialux_import_ifc` (one room per `IfcSpace`, new/legacy method, reflectance options), `dialux_set_room`, `dialux_set_reflectances` … Requires Portuguese UI, DIALux Pro (or "Unlock Non-Members" add-on) for non-member luminaires; login must exist (does not type passwords — good).
**No licence file** → default "all rights reserved": cannot be reused as code. **Value**: independent **[CLAIM]** that UIA on evo 14 (5.14.0.5) exposes enough AutomationIds to drive STF/IFC import, room edits, calculation, PDF export; and a good verification-by-readback design. Locale dependence is a risk.

## 4. moisesbritez92/dialux-mcp — read: README, tree
Python, STF + pywinauto, evo `5.13.0.9593` (Spanish UI), 2 commits, no licence. Low evidence; reference only.

## 5. MCP_Dialux (Marcos Castañeda) and giedriusjj fork — read: README, tree
File-only DWG/DXF → STF converter with room reconstruction, grid layouts, and UNE-EN 12464-1 lookup from the user's own PDF. MIT. Useful as a design reference for the *geometry-engine* (polygon rebuild, checks, "what must be finished manually" lists). Takes no DIALux runtime dependency. The standard tables come from a licensed PDF supplied by the user — do not embed.

## 6. Cross-cutting observations
| Question | Finding |
|---|---|
| Is there a public DIALux API they use? | No. Every project relies on private mechanisms (UIA or internals) or STF files. |
| Are STF specs public? | A repo says the STF specification is confidential/not distributed; rafael's repo says "STF 1.0.5". We must not infer STF grammar from third-party code without verifying it against an STF our own DIALux exports. |
| Evidence of automated tests against real DIALux? | Only author statements. CI cannot run DIALux. |
| Malicious-code risk | Not assessed beyond reading a few files; none observed in what was read. Do **not** run any of these binaries or `build.ps1` without a sandbox and approval. |
| Ideas reusable under our rules | Yes (patterns), no code copied. MIT repos could be adapted later with attribution; unlicensed ones cannot. |

## 7. Classification
| Repo | Class |
|---|---|
| go-dialux-mcp | Architectural reference only (legal gate); code adaptable in principle (MIT) but tainted by provenance questions |
| Wassim fork | Not suitable as a base (3 commits, binary release, inherited issues); version hint only |
| rafaelcruzmartins/mcp-dialux | Architectural reference only (no licence) |
| moisesbritez92/dialux-mcp | Not suitable (no licence, outdated build, thin) |
| MCP_Dialux / giedriusjj fork | Adaptable with modifications (MIT) for DWG→STF geometry ideas, pending STF spec verification |

## 8. Approval requested before deeper inspection
To go beyond README/tree level (e.g. read `NativeApi.cs`, run `check-mcp.ps1`) I would need approval; executing anything should happen only in a sandbox VM without DIALux. Not requested for now.
