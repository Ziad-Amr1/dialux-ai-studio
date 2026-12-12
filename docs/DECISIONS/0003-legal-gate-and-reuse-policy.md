# ADR-0003: Legal gate for reverse-engineering-adjacent techniques, and reuse policy

Status: **accepted — 2026-12-13**

## Context
DIALux Terms of Use §5(4) prohibit modification, decompiling and other reverse engineering; automation, API use and in-process hooks are not addressed (`docs/reports/LICENSING_INVESTIGATION.md`). Third-party DIALux MCP projects describe decompilation-derived internals. Local sibling projects offer reusable patterns with differing licences (`docs/reports/LOCAL_MCP_ECOSYSTEM_REVIEW.md`).

## Decision
**Gate G-LEGAL** — until DIAL clarifies in writing (or counsel advises), this repository will not contain or run:
- decompiled or decompilation-derived vendor code/knowledge (including copied third-party code whose provenance is that),
- startup hooks, injection, or reflection-based invocation of DIALux internals,
- member-level metadata dumps of DIALux assemblies (file listings, manifests, UI strings and version info remain allowed),
- any bypass of licence, login or entitlement checks, any modification of DIAL files.

**Reuse policy**: order of preference = (1) independent libraries, (2) generic MCP utilities, (3) adapted patterns, (4) reimplementation of DIALux logic. Every adopted component gets an ADR note: origin repo, commit, path, licence, attribution, modifications. No whole-repo copies, no unlicensed or proprietary code without the owner's written confirmation, no submodules unless ≥2 projects share the code. Sibling repositories are never modified from this project.

## Consequences
Limits the native route; clarifies what can be done now. The gate is lifted only by a new ADR citing the clarification.
