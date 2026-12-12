# Contributing

- Branches: `main` is stable; use `feature/<topic>`, `research/<topic>`, `fix/<topic>`.
- Commits: Conventional Commits (`feat:`, `fix:`, `docs:`, `chore:`, `test:`, `refactor:`).
- Evidence first: a capability claim needs a test or an experiment ID in `docs/DIALUX_INTEGRATION_RESEARCH.md`.
- Significant design choices → ADR in `docs/DECISIONS/`.
- Never commit: secrets, personal files, `.evo`/`.dlx` projects, manufacturer photometry, DIAL binaries.
- Experimental reverse-engineering code → `research/experimental/` only.
- Python: `ruff check` + `ruff format`, `pytest`. .NET: `dotnet format`, net8.0 target.
- Run `scripts/validate_repo.ps1` before committing.
