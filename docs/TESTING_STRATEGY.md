# Testing Strategy

| Layer | Location | Needs DIALux? | Purpose | CI |
|---|---|---:|---|---|
| Unit | tests/unit | No | Engines, schemas, serializers, CLI, validators | Ubuntu + Windows |
| Platform-independent integration | tests/integration with @pytest.mark.integration | No | Multi-module workflows with fake bridge/files | Ubuntu + Windows |
| DIALux integration | tests/integration with @pytest.mark.integration and an explicit environment guard | Yes | UIA and file-exchange behavior against a disposable project | Owner-run/self-hosted Windows only |
| Compatibility | tests/compatibility with @pytest.mark.compatibility | Yes | Per-build capability matrix | Owner-run/self-hosted Windows only |
| Regression / E2E | Phase 7 | Yes | Fixture → design → calc → QA → report | Owner-run/self-hosted Windows only |

## Standard checks

The GitHub Actions Ubuntu job installs the project in editable mode, runs Ruff, compiles the Python sources, and runs all tests except the explicitly marked DIALux integration and compatibility groups. A Windows job runs repository integrity and PowerShell parser checks and repeats the platform-independent Python suite.

The default local command is:

    python -m pytest -m "not integration and not compatibility" -q

A test must be marked integration or compatibility only when it truly needs that environment. Do not mark an unrelated failing test as skipped to make CI green.

## PDF parser regression fixtures

tests/unit/test_report_pdf_fixtures.py generates three small synthetic DIALux-style PDF fixtures at test time with ReportLab and invokes the real parser. The PDFs are created only in temporary directories and contain no customer data, real project names, or manufacturer photometry. Fixtures contain no customer data, real project names, or manufacturer photometry. Coverage includes:
- A complete synthetic report with extractable room-list fields.
- An incomplete report with missing/non-numeric values.
- A report with no calculation results.

The parser must preserve unknown values as None; tests must not infer missing values.

## Evidence rules

- No capability is documented as verified without a named, repeatable test or recorded experiment ID.
- Native results are compared with values read from DIALux UI at least once per fixture, with screenshot evidence retained by the owner.
- Write-path tests use disposable copies and assert the expected post-state.
- CI never opens, imports into, saves, or calculates a DIALux project.
- Static source inspection, parser tests, and fake-bridge tests do not prove native DIALux runtime behavior.
