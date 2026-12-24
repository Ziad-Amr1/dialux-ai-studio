# Version Compatibility & Environment Report

Snapshot: 2026-12-12 (machine-specific details generalised).

## Tested / observed matrix
| Component | Version | Notes |
|---|---|---|
| DIALux evo (x64) | **5.14.1.2** | Observed; no runtime test performed |
| DIALux runtime | .NET 8.0 (NETCore + WindowsDesktop) | per runtimeconfig |
| DIALux Bridge for Autodesk Revit | 1.1.0 | Installed, unstudied |
| OS | Windows (x64) | |
| Git | 2.56 | |
| Python | 3.12.10 | project requires ≥ 3.11 |
| .NET SDK | 8.0.407, 10.0.302, 11.0.100 | bridge targets **net8.0** to match DIALux's runtime; use SDK 8 for builds |
| .NET runtimes | 7.0.0, 8.0.10/14/34, 10.0.x, 11.0.0 (NETCore + WindowsDesktop) | 8.0.x present ✔ |

## DIALux 5.14.1.2 runtime preflight

A read-only UIA action (`version`) and MCP tool (`dialux_evo_version`) now report the running executable's file version and exact match against 5.14.1.2. This has not yet been executed against the user's interactive desktop. A matching version does not verify import, UI controls, writes, calculation, or export; those remain disabled until local acceptance tests pass. See [EVO 14.1 automation status](EVO_14_1_AUTOMATION_STATUS.md).

## Dependencies (planned, none installed yet)
| Layer | Dependency | Phase | Reason |
|---|---|---|---|
| Python | `mcp` (official SDK), `pydantic`, `ifcopenshell` (optional), `ezdxf` (optional) | 3–4 | Protocol, schemas, exchange formats |
| Python dev | `ruff`, `pytest`, `mypy` | 0 | declared as extras only |
| Python UIA fallback | `pywinauto` (optional extra) | 1/2 | Only if strategy B adopted |
| .NET | `StreamJsonRpc` or hand-rolled JSON-over-stdio | 2 | Bridge protocol |

No dependency has been installed during initialization.

## Compatibility policy
- Bridge refuses to enable strategy C on an unlisted DIALux build unless `--allow-unverified-version` is set explicitly; strategy A/B report capability flags per build.
- Each supported build gets a row here, produced by `tests/compatibility`.
- DIALux auto-updates may invalidate rows; the gate compares file version of `DIALux_x64.exe`.

| DIALux build | Detect | Open | Inspect | Write | Calculate | Export | Verified by |
|---|---|---|---|---|---|---|---|
| 5.14.1.2 | static ✔ | ? | ? | ? | ? | ? | pending Phase 1 |
