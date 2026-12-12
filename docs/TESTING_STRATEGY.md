# Testing Strategy

| Layer | Location | Needs DIALux? | Purpose |
|---|---|---|---|
| Unit | `tests/unit` | No | Engines, schemas, validators, approval logic (fake bridge) |
| Integration | `tests/integration` (`@pytest.mark.integration`) | Yes | Bridge ↔ DIALux on synthetic fixtures; skipped when not installed |
| Compatibility | `tests/compatibility` | Yes (per version) | Capability matrix per DIALux build; produces `docs/VERSION_COMPATIBILITY.md` rows |
| Regression / E2E | Phase 7 | Yes | Fixture → design → calc → QA → report |

Rules
- No capability is documented as verified without a named, repeatable test or recorded experiment ID.
- Fixtures are synthetic (self-authored rooms, generic photometry); proprietary content is forbidden (`tests/fixtures/private/` ignored).
- Native results are compared with values read from the DIALux UI at least once per fixture (recorded as screenshot evidence).
- Write-path tests assert backup exists, diff matches, and post-state re-read equals intent.
- CI (GitHub Actions) runs only hardware-free tests: lint, unit tests, repository validation. DIALux tests run on a local/self-hosted Windows runner.
- Current state: **no tests yet**; `scripts/validate_repo.ps1` checks repository integrity.
