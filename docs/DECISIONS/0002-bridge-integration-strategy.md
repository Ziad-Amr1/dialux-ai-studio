# ADR-0002: DIALux bridge integration strategy

Status: **accepted (provisional) — 2026-12-13**, supersedes the 2026-12-12 proposal. Re-open when any trigger in "Review triggers" fires.

## Context
No public automation API exists. Phase 1 evidence (`docs/reports/INTEGRATION_STRATEGY_COMPARISON.md`):
A file exchange is feasible and safe but limited; B UI Automation is the only non-private route that can trigger native calculation but is unverified on this build; C native .NET (startup hook / isolated host) is the most capable but depends on private interfaces, third-party knowledge obtained by decompilation, and Terms §5(4) ("no modification, no decompiling or other reverse engineering") whose application to hooks/reflection is unclear.

## Decision
1. Adopt a **Hybrid architecture**: `IDialuxBackend` with capability flags; backends `FileExchangeBackend` (A) and `UiAutomationBackend` (B) are the implementation targets for Phases 2–5.
2. **Backend C is not implemented.** It stays a documented option behind **Gate G-LEGAL** (written clarification from DIAL, or legal advice) *and* an owner decision, and would be a separate, opt-in, version-gated component.
3. No generic reflection/"call any method" RPC will ever be exposed to agents; any future C backend must expose an allow-listed set of operations.
4. Phase 2 starts only after the Phase 1 review and experiments E-002/E-004 (see roadmap).

## Consequences
- Slower to the full vision; weaker for result extraction until report-export formats are catalogued.
- Licensing position stays defensible; the architecture does not preclude C.
- Per-build UI maps and compatibility tests become a core cost.

## Review triggers
E-002 shows no usable UIA tree; STF/IFC round-trip too lossy; DIAL answers the licensing questions (either way); DIALux changes build; a supported API appears.
