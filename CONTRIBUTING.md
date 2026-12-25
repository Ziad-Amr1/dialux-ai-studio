# Contributing

## Repository structure

- src/cli/dialux_cli/: installable command-line interface.
- src/agent-runtime/: agent runtime and capability routing.
- src/mcp-server/: MCP server, schemas, and tool handlers.
- src/project-engine/: read-only EVO archive inspection and DIALux PDF parsing.
- src/dialux-bridge/: Windows UI Automation and process inspection.
- src/lighting-engine/: local photometry, proposals, and external calculations.
- src/geometry-engine/: IFC material inspection and planning.
- src/reporting/: HTML reporting.
- scripts/: compatibility launchers and owner-run PowerShell probes.
- tests/unit/: platform-independent unit tests.
- tests/integration/: tests requiring a local DIALux environment.
- tests/compatibility/: per-build compatibility checks.
- tests/fixtures/: synthetic, non-confidential regression fixtures.
- research/experimental/: isolated investigation code; never imported by runtime packages.

## Development setup

Python 3.11 or later is required.

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install --upgrade pip
    python -m pip install -e ".[dev]"

The editable install provides the dialux-ai command. To start the stdio MCP server, run python scripts/run_dialux_mcp.py from the repository root.

## Verification

    python -m ruff check scripts src tests
    python -m pytest -m "not integration and not compatibility" -q
    python -m compileall -q src scripts
    powershell -NoProfile -File scripts/validate_repo.ps1

The standard test suite must not require DIALux Desktop. Tests requiring an interactive DIALux installation must be marked integration; per-version checks must be marked compatibility. Do not silently skip unrelated failing tests.

## Code quality

- Keep package imports installable; do not add sys.path.insert() workarounds.
- Add regression tests for bug fixes and preserve existing CLI behavior where practical.
- Prefer explicit serializers such as to_dict() over direct __dict__ access.
- Keep external calculations clearly distinguished from native DIALux results.
- Keep native DIALux write capabilities disabled until a version-specific path, approval, backup, and read-back verification are implemented.
- Avoid adding dependencies unless the existing functionality needs them.

## Security restrictions

- Never modify original DIALux project files. Work only on disposable copies.
- Do not use --allow-original in normal workflows.
- Do not add generic shell execution, eval, arbitrary PowerShell, undocumented API calls, injection, or licence bypasses.
- Do not claim approval-token protection: the current user_confirmed boolean is not a single-use approval token.
- Keep generated files in a dedicated scratch/output directory.
- Do not commit secrets, client project files, DIALux binaries, or third-party photometry.

## Verification vocabulary

| Status | Meaning |
|---|---|
| VERIFIED-STATIC | Confirmed by source inspection, schema inspection, or static validation only. |
| UNVERIFIED | Implemented or plausible, but no repeatable runtime evidence confirms it. |
| UNSUPPORTED | Not supported by the current implementation or available evidence. |
| PLANNED | Intended for future work; not implemented. |
| IMPLEMENTED | Code exists; this alone does not prove it works. |
| TESTED | A named automated or owner-run test was executed and its result recorded. |
| VERIFIED | The required test passed and evidence is retained; scope and DIALux build must be stated. |
| BLOCKED | Execution requires an unavailable owner environment, permission, or dependency. |

A contributor may upgrade a capability status only when they link the repeatable test or experiment evidence and identify the tested DIALux build where relevant.

## Pull requests

- Branch from the current development head; use fix/<topic>, feature/<topic>, or research/<topic>.
- Use Conventional Commit prefixes (fix:, feat:, docs:, test:, refactor:, chore:).
- Describe behavior changes, security implications, tests, and any remaining limitations.
- Keep changes small and isolated; update documentation when implementation status changes.
