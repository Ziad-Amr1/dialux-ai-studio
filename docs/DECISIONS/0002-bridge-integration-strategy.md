# ADR-0002: DIALux bridge integration strategy

Status: **proposed — pending Phase 1 experiments**

## Context
No public automation API found. Options: A file exchange + exports; B UI Automation; C in-process use of internal .NET interfaces
(DIALux is a .NET 8 app with separable `*.Interfaces` assemblies). See `SYSTEM_ARCHITECTURE.md`.

## Decision (provisional)
Bridge is a .NET 8 (`net8.0-windows`) process behind a backend-agnostic `IDialuxBackend` with capability flags.
Implement A and B first. C is considered only after EULA review (Phase 1.2), runs in an isolated dedicated DIALux process,
is opt-in, version-gated, and lives behind the same interface so it can be removed without touching the MCP server.

## Consequences
Honest capability reporting per backend; slower initial progress; avoids premature coupling to unsupported internals.
Revisit when Phase 1 exit criteria are met.
