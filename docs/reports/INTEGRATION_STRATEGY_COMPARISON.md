# Integration Strategy Comparison

Date: 2026-12-13 · Workstream 6. Scores are qualitative judgements from the evidence in the sibling reports (1 = poor, 5 = good; for *complexity*, *risk*, *difficulty* a higher score means **better**, i.e. lower complexity/risk). They are not measurements.

## Approaches
- **A. File-based**: generate/consume STF, IFC, DXF/DWG; open `.evo` by file association; read results from exported reports/CAD exports. Human (or UIA) performs the import/export clicks.
- **B. Windows UI Automation**: drive DIALux's own UI from an external process.
- **C. Native .NET**: either (C1) startup-hook session inside a DIALux process we launch, or (C2) isolated host that loads installed assemblies in our process.
- **D. Hybrid**: A as the data plane, B as the control plane, C as an optional, separately-gated accelerator behind the same interface.

## Matrix
| Criterion | A. File | B. UIA | C. Native .NET | D. Hybrid (A+B, C gated) |
|---|---|---|---|---|
| **Technical feasibility** | 3 — import/export UI exists (verified-static); fidelity and results export unverified | 3 — WPF app; third-party claims it works; our own tree not yet seen | 4 *if allowed* — third-party claims full cycle on 5.14.1.2; unverified here | 4 |
| **Capability ceiling** (create/edit/calc/results/report) | 2 — geometry in, luminaire placement poor (dummy luminaires), results only via export | 4 — can do whatever the UI can, results via report export; viewports opaque | 5 — typed access to objects, calc lifecycle, structured results | 5 |
| **Reliability** | 4 for the file part; the unattended import step needs B | 2–3 — dialogs, locale, timing | 3 — fails hard on internal changes, but deterministic when matched | 3–4 |
| **Development complexity** (higher = easier) | 4 | 3 | 1 — needs deep internals knowledge | 3 |
| **Version compatibility** | 4 — formats change slowly (still need re-tests) | 2 — per-build UI maps, locale | 1 — per-build internals (third parties pin exact build) | 3 |
| **Performance** | 3 | 2 | 5 | 4 |
| **Licensing risk** (higher = safer) | 4 — plain use of import/export | 3 — silent in terms; normal UI use | 1–2 — §5(4) modification/RE; knowledge provenance | 3 (C kept off by default) |
| **Security / safety** (higher = safer) | 5 | 4 | 2 — in-process code with wide reflective surface unless strictly allow-listed | 4 |
| **Testing difficulty** (higher = easier) | 4 — file artefacts are diffable | 2 — needs interactive desktop | 3 — needs DIALux install, no UI | 3 |
| **Long-term maintainability** | 4 | 2 | 2 | 3–4 |
| **Fit to "native calculation only" principle** | ✔ (DIALux computes) | ✔ | ✔ | ✔ |

## Reasoning
- **A alone cannot deliver the vision** (no luminaire fidelity, no calculation trigger, no unattended import). But it is the safest *data plane*, the only approach with diffable artefacts, and the base of everything else.
- **B is the only route that is neither legally prohibited nor private-API based** and can trigger native calculation; its weakness is brittleness — mitigated by version-gated UI maps, read-back verification (pattern demonstrated by third parties), and a narrow set of workflows (import → calculate → export).
- **C is technically strongest but currently legally unresolved**, version-fragile, and its safe use needs an *allow-listed* operation set rather than a generic reflection RPC. The only available knowledge of the internals comes from third parties whose method (decompilation) §5(4) prohibits. It must not be chosen "because it is more powerful".
- **D** keeps the MCP and bridge contracts independent of the backend (`IDialuxBackend` + capability flags), so C can be added or removed without redesign. Order matters: A → B → (C only after G-LEGAL).

## Recommendation
**D (Hybrid), staged: A + B now; C explicitly deferred behind Gate G-LEGAL.** Rationale: only A and B can be developed with defensible licensing posture; both can be verified with the smallest experiments (E-002…E-006); the architecture does not preclude C.

## What would change the recommendation
| Event | Effect |
|---|---|
| UIA tree shows almost no usable controls (E-002) | Demote B; A would require manual import/export clicks → "assisted workflow" product |
| STF/IFC round-trip loses luminaires/results (E-004/E-006) | A limited to geometry; results via report only |
| DIAL confirms in writing that startup hooks/reflection are acceptable (or offers an SDK) | Promote C to primary for read/calc paths; keep B as fallback |
| DIAL objects to automation | Product scope limited to file preparation + assisted import (A) |
