# Security and Safety

## Principles
1. **No arbitrary execution.** The MCP server exposes only named tools. No generic shell/eval/"run script" tool. Bridge executes only an allow-listed command set.
2. **No untrusted code loading.** The bridge never loads assemblies other than DIALux's own installed ones (and only when strategy C is explicitly enabled by config + user approval). Third-party repos are reviewed read-only, never run outside a sandbox.
3. **Human-in-the-loop.** Every write/destructive tool requires an `approval_token` issued after the user sees a dry-run diff. Approvals are single-use and scoped to one operation hash.
4. **Originals are never modified.** Operate on timestamped copies (`artifacts/work/…`); originals are opened read-only or copied first.
5. **Backup & rollback.** Backup before every write; restore tool; verification after write; rollback on failed verification.
6. **No DIALux binary modification.** No patching, no replacing files in the install dir, no licence/entitlement tampering.
7. **Secrets & privacy.** No credentials in repo; `.env` ignored; logs must not contain personal paths beyond what is needed — redact user profile paths in committed reports; client project data (`*.evo`, `.opk2`, photometry) is git-ignored.
8. **Local only.** MCP server uses stdio by default; any network transport requires explicit config and auth.
9. **Undocumented endpoints.** Local services (e.g. DIAL Communication Framework) are not probed/attacked; investigate only through documentation or read-only inspection.
10. **Audit trail.** Every operation records inputs, outputs, tool version, DIALux build, hash of project before/after.

## Threat model highlights
| Threat | Control |
|---|---|
| Prompt-injected agent triggers destructive change | Approval gate, copy-only writes, path allow-list |
| Path traversal in file arguments | Resolve & confine to configured workspace roots |
| Malicious third-party reference code | Read-only review, sandbox |
| Corrupting user's open DIALux session | Dedicated evo process for automation; refuse to attach to a session with unsaved changes |

## Experimental code policy
Reverse-engineering code lives only in `research/experimental/`, is excluded from packages, and carries a README stating its legal/safety status.
