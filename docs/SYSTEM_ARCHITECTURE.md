# System Architecture (provisional; strategy decided in ADR-0002, 2026-12-13)

```mermaid
flowchart LR
  Agent[AI agent / MCP client] -- MCP stdio --> MCP[Python MCP server]
  MCP --> WF[Workflow orchestration]
  WF --> PE[project-engine]
  WF --> GE[geometry-engine]
  WF --> LE[lighting-engine]
  WF --> QA[qa-engine]
  WF --> RP[reporting / evidence]
  MCP -- JSON-RPC, versioned --> BR[C# dialux-bridge net8.0]
  BR --> D1[Strategy A: file exchange IFC/DXF/STF + exports]
  BR --> D2[Strategy B: UI Automation]
  BR --> D3[Strategy C: native .NET - NOT IMPLEMENTED, gate G-LEGAL]
  D1 & D2 & D3 --> DX[DIALux evo]
```

## Components
| Component | Language | Responsibility | Depends on |
|---|---|---|---|
| `src/mcp-server` | Python | MCP protocol, tool registry, schema validation, approval gating, orchestration | bridge client, engines |
| `src/dialux-bridge` | C# net8.0 | Only component that touches DIALux. Detect, launch, open, inspect, write, calculate, export. Returns structured results; each backend strategy hidden behind one interface | DIALux install (referenced, never vendored) |
| `src/project-engine` | Python | Neutral project model (rooms, surfaces, luminaires, calc objects); snapshot/diff | – |
| `src/geometry-engine` | Python | Coordinates/units, polygon validation, IFC/DXF/STF writers & readers | project-engine |
| `src/lighting-engine` | Python | Requirements, luminaire catalog abstraction, placement strategies, calc parameters, target comparison | project-engine |
| `src/qa-engine` | Python | Rule-based checks; every finding tagged `normative` / `project-target` / `advisory` | all engines |
| `src/reporting` | Python | Operation log, before/after, evidence bundles, audit trail | – |

## Cross-cutting rules
- **Single choke point:** only the bridge talks to DIALux; the MCP server never shells out arbitrarily.
- **Bridge strategy interface:** `IDialuxBackend` with capability flags (`CanOpen`, `CanCalculate`, …) so unsupported backends report honestly.
- **Provenance:** every numeric result carries `source` (`native-dialux` | `external`), `dialux_build`, `timestamp`, `input_hash`.
- **Write protocol:** backup → approval token → dry-run diff → apply on copy → verify by re-reading → record evidence.
- **Contracts:** JSON Schema in `docs/MCP_TOOL_SPECIFICATION.md`, bridge protocol versioned (`protocol_version`).
- **Isolation:** experimental reverse-engineering code lives only in `research/experimental/`, excluded from packaging.
- **Units:** SI internally (metres, lux, cd); conversions at the edges; coordinate system documented per backend.

## Bridge strategy (ADR-0002, accepted provisional): Hybrid
| Option | Role | Status |
|---|---|---|
| A. File exchange (STF/IFC/DXF + exports) | **Data plane**: geometry in, deliverables/results out, backups, diffable artefacts | Implement (Phase 2) |
| B. UI Automation | **Control plane**: launch/attach, open copy, import wizards, trigger native calculation, export reports; read-back verification | Implement (Phase 2), needs E-002 |
| C. Native .NET (startup hook / isolated host) | Optional accelerator | **Not implemented**; gate G-LEGAL (ADR-0003); if ever added, allow-listed operations only, never generic reflection RPC |

Comparison and scoring: `docs/reports/INTEGRATION_STRATEGY_COMPARISON.md`.

## Bridge internals (target)
```
dialux-bridge/
  Core/         BCL-only: ToolDefinition, PermissionLevel, Status/Error contract, pipe framing,
                endpoint-ownership guard, structured diagnostics   (pattern: revit-ai-agent Core)
  Backends/     IDialuxBackend (+ capability flags)
                FileExchangeBackend, UiAutomationBackend            (Backend C: absent)
  UiMaps/       per-DIALux-build UI maps (e.g. 5.14.1.2.json), locale-tagged
  Workspace/    copy-on-write project copies, backups, hashes
```
Channel MCP server ⇄ bridge: JSON over stdio or a `CurrentUserOnly` named pipe, request IDs, bounded message size, timeouts; no code-execution tools.

## Reusable generic parts vs DIALux-specific parts
| Generic (candidate to extract / adapt) | DIALux-specific (stays in this repo) |
|---|---|
| permission levels, status & error contract, approval tokens, path confinement, MCP skeleton, subprocess/solver wrapper pattern, evidence logging | UI maps, STF/IFC/DXF handling, result parsers/report-export parsers, lighting requirement models, QA rules |

Source of each adopted idea is tracked per ADR-0003 and `docs/reports/LOCAL_MCP_ECOSYSTEM_REVIEW.md`.