# System Architecture (proposed, provisional)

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
  BR --> D3[Strategy C: in-process internal API host - gated]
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

## Bridge strategy options (decision: ADR-0002, pending Phase 1)
| Option | Pros | Cons |
|---|---|---|
| A. File exchange + exported results | Safest, no internals | Limited; result extraction format-dependent; STF unverified |
| B. UI Automation | No internals/ABI | Brittle, slow, needs interactive desktop |
| C. In-process host/inject into internal .NET interfaces | Richest, structured | Unsupported, EULA risk, version fragile, risk of data corruption |
| Recommendation | Start A+B, evaluate C only after EULA review, behind an explicit opt-in flag | |
