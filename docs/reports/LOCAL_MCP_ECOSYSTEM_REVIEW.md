# Local MCP Ecosystem Review

Date: 2026-12-13 · **Read-only.** No sibling repository was modified, built, run or committed to. Scope: `E:\course\03_Programming_Data\AI\Projects\*` (the parent directory) plus `tools/`. No other drives or folders were scanned. Methods: directory listings, `git` read commands (`branch`, `status --short`, `log -1`, `remote -v`), README/LICENSE/pyproject reads, targeted file reads/greps.

## 1. Ownership note
`LICENSE` files and git remotes of all sibling projects name **"Ziad Amr"** / GitHub `Ziad-Amr1`. Whether that is the DaiLux user, or someone whose code the user may reuse, is **not established by this review** — confirm before reusing code, especially for the **proprietary** `revit-ai-agent` licence ("All rights reserved"). I assumed "reusable subject to the stated licence".

## 2. Inventory
| Directory | Git | Branch (dirty files) | Last commit | Purpose |
|---|---|---|---|---|
| `revit-ai-agent` | yes | `feature/architectural-presentation-engine` (41 uncommitted) | 2026-10-02 | C#/.NET 8 Revit add-in + framework-free Core tool server; permissions, schemas, pipe protocol |
| `RevitAI_Studio` / `RevitAI_Studio_remediation` | yes (same remote; remediation is a worktree/clone on `pilot/detached-baseline`, clean, 72 commits) | studio: feature branch (72 dirty) | 2026-11-12 / 2026-11-29 | Revit add-in + Python FastAPI backend + shared protocol spec |
| `BIM_AI_Agent` | yes | main (clean) | 2026-07-22 | Revit MCP prototype (Flask + MCP), "AI proposes, Revit executes, human approves" |
| `rhino` (rhino-ai-mcp) | yes | `feature/arena-horizontal-isoptic-opt` (15 dirty) | 2026-12-09 | FastMCP server + in-Rhino HTTP bridge (127.0.0.1:9888), 13 tools |
| `rhino-acoustics` | yes (same remote) | `feature/acoustics-engine` (clean) | 2026-12-02 | acoustics engine on the Rhino MCP |
| `isimpa-ai-mcp` | yes | main (clean) | 2026-11-28 | MCP for I-SIMPA acoustic **solver**: headless solver runs, config builder, binary parsers, ISO 3382 metrics, standards benchmark |
| `blender-ai-mcp` | yes | main (clean) | 2026-11-28 | Blender MCP + addon bridge (socket) |
| `autocad_mcp` | no git | – | – | AutoCAD MCP via COM + in-process AutoLISP bridge, `pywin32` |
| `libresprite` | yes | feature branch (74 dirty) | 2026-11-27 | pixel-art MCP — unrelated |
| `blender` | yes | – | – | Project work data/outputs (CSV registers) — not code |
| `Door_Audit_Stage2`, `Working_TestCopy*`, `classified_rooms.json`, `.pytest_cache`, `tools/mcpb` (node_modules for MCP bundle tooling) | – | – | – | Data / outputs / tooling — not reusable components |
| **DIALux-related** | – | – | – | **None found.** `git grep -i dialux` over the tracked files of all 10 sibling git repos and a text search of `autocad_mcp`, `tools` and `Door_Audit_Stage2` returned 0 hits; no file/folder named *dialux* within 3 levels. Not searched: untracked files inside the git repos. |

Local Python environment [OBS]: `mcp 1.28.1`, `pydantic 2.12.5`, `pytest 9.1.1`, `ruff 0.15.22` already installed → no new dependencies are needed to start the MCP server. `ifcopenshell`, `ezdxf`, `pywinauto`, `shapely` are **not** installed.

## 3. Reuse matrix
| Project | Technology | Relevant capabilities | Reuse potential | License | Recommendation |
|---|---|---|---|---|---|
| `revit-ai-agent` (Core) | C# net8.0, BCL-only (no NuGet), xUnit-style tests | `PermissionLevel` (READ/SAFE_WRITE/DESTRUCTIVE_WRITE/ARBITRARY_CODE, fail-closed), `ToolDefinition`+`ToolArgumentSchema` (typed, max-length/pattern validation), `ToolRequestPipeline`, error-code taxonomy (19 codes incl. `PostCommitMismatch`, `PreconditionFailed`, `ChannelTimeout`), terminal status set (succeeded/failed/rejected/timeout/cancelled/too_late), named-pipe & file channels, endpoint-ownership guard, expected-state preconditions on writes (`expectedCurrentName`), diagnostics events. Docs: security, verification, tool-policy, communication | **High (pattern & adaptable code)** for the bridge protocol, permission/approval skeleton, schema validation and error contract. The Revit-specific parts (`RevitAddIn`, external-event handler) are the *pattern* for "marshal to the app's UI thread" | **Proprietary, all rights reserved** | **Adaptable with modifications** — only after the owner confirms/changes the licence; until then **architectural reference only**. Keep Core free of DIALux references exactly as ADR-0001 of that project does. Copy nothing yet. |
| `RevitAI_Studio(_remediation)` | C# add-in + Python FastAPI, `protocol_spec.json`, extensible-storage receipt store | `app/core/path_security.py` (confine writes under a root, reject UNC/null bytes/junctions/symlinks), approval & plan flow (`agent/planner.py`, `capability_registry.py`), idempotency **receipts** (`RevitExtensibleStorageReceiptStore`), `ActionDispatcher`/`IActionHandler`, project storage, LLM provider abstraction (LiteLLM), schema `shared/protocol_spec.json` | **Medium-High**: path confinement utility is generic and directly reusable; receipts/idempotency pattern; action-handler registry | MIT | **Directly reusable** for `path_security.py` (generic, MIT, attribution required); **Adaptable** for planner/receipt concepts; backend is overbuilt for our needs (don't import FastAPI backend). |
| `BIM_AI_Agent` | Python Flask + MCP, Revit | Simple "AI proposes, human approves" loop; early prototype | Low (superseded by the two above) | **None declared** | **Not suitable** (no licence; superseded). |
| `rhino` / `rhino-acoustics` | Python FastMCP + stdlib HTTP bridge inside Rhino | FastMCP tool declaration with pydantic validation, client proxy, main-thread marshalling (`Rhino.RhinoApp.InvokeOnUiThread`), headless fallback, `rhino_calculate_rt60` style engine-on-MCP; tests; acoustic result modelling | **Medium** for MCP server skeleton + tool schemas; **anti-pattern** for security: bridge has **no auth token** and exposes `execute_python_code` (`exec`) | MIT | **Adaptable** for server skeleton and client proxy; **do not copy** the arbitrary-code endpoint (violates our security principle #1). Useful design reference for evidence/result structuring in `rhino-acoustics`. |
| `isimpa-ai-mcp` | Python FastMCP; solver subprocess wrapper | Closest analogue to "run native solver, parse native results, compare with standard": `isimpa_client` (subprocess with timeouts, path validation, project scaffolding), binary result parsers, `validation.py`, standards benchmarking tables, ISO 3382 metrics, structured error handling | **Medium-High (pattern)**: external-solver orchestration, timeout/log capture, result parsing → benchmark flow maps to calculation → results → QA | MIT | **Adaptable** (patterns + `validation.py` helpers); domain code is acoustics, not reusable. |
| `blender-ai-mcp` | Python FastMCP + Blender addon socket bridge | Bridge + client + MCP server layering; packaging for MCP registry (glama.json) | Medium (structure) | MIT | **Architectural reference**. |
| `autocad_mcp` | Python + COM + injected AutoLISP | COM-based attach to a running desktop app, JSON file handshake for results | Medium as *UI-less automation pattern* for **AutoCAD** (relevant if DWG preparation via AutoCAD is wanted); not DIALux | MIT | **Architectural reference**; potential future *DWG/DXF preprocessing helper* if AutoCAD is licensed — separate optional component. |
| `libresprite` | Python MCP | none relevant | None | none | **Not suitable.** |
| `tools/mcpb` | Node tooling | MCP bundle (`.mcpb`) packaging tools for Claude Desktop | Low-Med (deployment) | n/a (npm deps) | Useful later in Phase 8 for packaging; not now. |
| `blender`, `Door_Audit_Stage2`, `Working_TestCopy*` | data | none | None | n/a | **Not suitable** (project data; contains Revit model data — never copy into this repo). |

## 4. Answers to the specific questions
| Pattern | Where it exists | Compatible with DIALux? |
|---|---|---|
| **Native application bridge** | Revit add-in + named-pipe/file channel (`revit-ai-agent`), Rhino in-process HTTP, Blender socket, AutoCAD COM | The *shape* (MCP server ⇄ local channel ⇄ app-side executor) is generic. DIALux has **no add-in/extension API** (see .NET report), so the app-side executor would be UIA/Win32 (B) or a gated hook (C) — not a Revit-style add-in. |
| **External-event execution (UI-thread marshalling)** | Revit `ExternalEvent`, Rhino `InvokeOnUiThread` | For C1 (startup hook) the equivalent is WPF `Dispatcher.InvokeAsync` (as third-party code does). For B it is irrelevant (out of process). |
| **Transaction management** | Revit transactions; verification via `PostCommitMismatch` | DIALux has internal project transactions (third-party claim) but none exposed to us. Substitute: **backup + copy-on-write + post-state read-back** (ours). |
| **Human approval workflows** | `PermissionLevel` fail-closed + planned approval (BL-007) in `revit-ai-agent`; plan→approve→execute in RevitAI_Studio | **Fully reusable concept**; implement approval tokens bound to an operation hash (see SECURITY_AND_SAFETY). |
| **Structured action schemas** | `ToolArgumentSchema`, `protocol_spec.json`, pydantic models in MCP servers | Reusable; we'll define pydantic models in Python and mirror them as JSON Schema for the bridge. |
| **Application state inspection** | `revit_get_active_document_info`, `dialux_status`-style tools | Concept reusable; DIALux implementation via UIA/window title or file inspection. |
| **Evidence collection** | RevitAI_Studio phase reports, receipts; `Door_Audit_Stage2` style audit docs; isimpa logs | Reuse the *discipline* (evidence per operation); our reporting engine will implement it. |
| **Automated validation** | `PostCommitMismatch`, `expected…` preconditions, `validation.py` | Directly applicable: *expected-state preconditions* on every write tool. |

## 5. Reuse strategy (order of preference per brief)
1. **Independently licensed libraries**: `mcp` (Python SDK, already installed), `pydantic`. Later: `ifcopenshell` (LGPL — review), `ezdxf` (MIT), `pywinauto` (BSD) — only when the corresponding experiment demands it.
2. **Generic MCP infrastructure** from your own MIT projects: `rhino` server skeleton (without exec), `RevitAI_Studio/ai_backend/app/core/path_security.py`.
3. **Adapt integration patterns**: permission levels and error/status contract from `revit-ai-agent` (after licence confirmation), isimpa solver-wrapper pattern, receipts/idempotency.
4. **Reimplement DIALux-specific logic** (UIA maps, STF/IFC handling, result parsers) in `src/dialux-bridge` and `src/geometry-engine`, isolated from the generic parts.

**Mechanics**: do not copy repositories. When code is adopted, record in `docs/DECISIONS/` an ADR entry with: origin repo, commit hash, source path, licence, attribution text, modifications. Prefer extracting a small **shared package** (e.g. `mcp-bridge-kit`: permission levels, error contract, path confinement, approval tokens) into its own repo and consuming it via a pinned dependency/submodule — **only** if two or more projects will use it; otherwise copy ≤ a few files with attribution. No submodule now.

## 6. Risks
- Uncommitted work exists in `revit-ai-agent`, `RevitAI_Studio`, `rhino`, `libresprite`: anything read from the working tree may change or be discarded; pin to commits when adopting.
- Ownership/licence mismatch (proprietary vs MIT) inside one author's repos → resolve before mixing.
- Rhino bridge pattern lacks authentication and offers code execution → do not replicate.
- None of these projects has ever interfaced with DIALux; their bridges rely on vendor extension APIs that DIALux does not provide.

## 7. Roadmap impact (reflected in `IMPLEMENTATION_ROADMAP.md`)
- Phase 2 (bridge) design starts from the **`revit-ai-agent` Core contract** (permissions, status, error codes, pipe framing, ownership guard) but implements UIA/file backends.
- Phase 3 (MCP server) starts from the `rhino` FastMCP skeleton minus `exec`, plus `path_security.py`.
- Phase 5/7 take the `isimpa-ai-mcp` pattern: run native → parse native → compare to standard → structured QA.
- New task 0.5: confirm licence/ownership of reuse candidates (owner action).
