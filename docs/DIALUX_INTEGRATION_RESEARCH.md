# DIALux Integration Research

Living notes. Facts are tagged with the vocabulary from `TECHNICAL_FEASIBILITY_AUDIT.md`.

## Official / public surface
- No documented public API, COM interface, or CLI was found in the install directory (VERIFIED-STATIC absence in `C:\Program Files\DIAL GmbH\DIALux`; not exhaustive).
- Plugin interfaces observed are for manufacturer catalogs and furniture/daylight data sources (VERIFIED-STATIC).
- Official BIM exchange: *DIALux Bridge for Autodesk Revit 1.1.0* is installed (VERIFIED-STATIC). Mechanism not yet studied.
- Web summaries (2026-12-12, secondary sources, UNVERIFIED): no public API/CLI; STF dropped in evo. The local presence of `Dialux.ImportStf.dll` contradicts the latter → experiment 1.7.

## Interchange formats
| Format | Direction | Local evidence | Status |
|---|---|---|---|
| STF | import | `Dialux.ImportStf.dll` | UNVERIFIED works |
| IFC | import / export | `ImportIfc`, `Export.Ifc.Implementation`, Xbim | UNVERIFIED |
| DWG/DXF | import | `ImportDwg` | UNVERIFIED |
| DIALux 4 (`.dlx`) | import | `ImportDlx4` | UNVERIFIED |
| LDT/IES | luminaire data import | `LuminaireDataImport` | UNVERIFIED |
| `.evo` project | native | – | format unknown |

## Known candidate technique families
1. File exchange + export parsing.
2. UI Automation (WPF → UIA).
3. In-process host loading DIALux's own interfaces (reflection / startup hook / separate host process). Unsupported by DIAL, version-fragile; gated by legal review.

## Open-source references (not yet audited – see audit §4)
`FaintGhost/go-dialux-mcp`; Python `dialux-mcp` variants. Audit template to fill per repo: architecture, approach, features claimed vs. demonstrated, licence, last commit, code quality, security risks, reusable ideas (not code).

## Experiment log
| ID | Date | Experiment | Result |
|---|---|---|---|
| E-001 | 2026-12-12 | Static install inventory (`scripts/inspect_dialux_install.ps1`) | Done – `docs/reports/install_inventory_2026-12-12.md` |

Rules: experiments touch only disposable copies; raw outputs go to `docs/reports/`; no proprietary content committed.
