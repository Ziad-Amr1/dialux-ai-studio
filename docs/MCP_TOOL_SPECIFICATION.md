# MCP Tool Specification (draft – nothing implemented)

Conventions: all tools return `{ ok, data, error?, provenance, request_id }`. Tools marked **W** are write operations:
they require `approval_token`, create a backup, support `dry_run`, and are logged. Status of every tool: **PLANNED**.

| Phase | Tool | Type | Purpose |
|---|---|---|---|
| 3 | `dialux_detect_installation` | R | Version, path, runtime, compatibility verdict |
| 3 | `dialux_get_status` | R | Running? open project? bridge strategy and capability flags |
| 3 | `dialux_list_capabilities` | R | Honest list: implemented / experimental / unsupported |
| 3 | `dialux_inspect_project` | R | Rooms, surfaces, luminaires, calc objects (to the extent verified) |
| 3 | `dialux_get_audit_log` | R | Operation history |
| 4 | `dialux_open_project` | W-lite | Open a *copy*; never the original |
| 4 | `dialux_backup_project` / `dialux_restore_backup` | W | Safe rollback |
| 4 | `dialux_create_project` | W | New project (via verified path) |
| 4 | `dialux_create_room` / `dialux_modify_room` | W | Geometry |
| 4 | `dialux_place_luminaires` / `dialux_configure_luminaire` | W | Luminaires |
| 5 | `dialux_configure_calculation` | W | Calc objects & parameters |
| 5 | `dialux_run_calculation` | W | Native calculation, async with progress/timeout |
| 5 | `dialux_get_results` | R | Illuminance, uniformity, etc. with provenance |
| 6 | `design_parse_requirements` | R | NL → structured requirements |
| 6 | `design_propose_layout` | R | Proposal only; no changes |
| 6 | `design_apply_proposal` | W | Executes approved proposal |
| 7 | `qa_run_checks` | R | Structured QA report |
| 7 | `report_export` / `project_export` | W-lite | Deliverables to `artifacts/` |

Error codes (draft): `NOT_INSTALLED`, `VERSION_UNSUPPORTED`, `NOT_RUNNING`, `CAPABILITY_UNSUPPORTED`,
`APPROVAL_REQUIRED`, `BACKUP_FAILED`, `VERIFICATION_FAILED`, `CALCULATION_INCOMPLETE`, `TIMEOUT`, `BRIDGE_ERROR`.

Requirement targets in QA/lighting tools use a tagged structure:
`{ value, unit, level: "normative"|"project-target"|"advisory", reference }`.
