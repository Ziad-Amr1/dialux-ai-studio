# Phase 1 Executive Summary

Date: 2026-12-13 · Branch `research/phase1-investigation` · Supporting reports in this folder. Status labels: **VERIFIED** (observed locally), **CLAIMED** (third-party only), **UNVERIFIED**, **BLOCKED**.

## 1. What is confirmed (VERIFIED, static)
- DIALux evo build **5.14.1.2**, .NET 8 WPF, modular, signed by DIAL GmbH; the calculation engine runs in a separate process (`Dialux.ExtProcCalc.exe`).
- The app contains STF, IFC, DWG/DXF and DIALux 4 importers, IFC export code, and UI texts for **Load STF file / Save STF file**, an **IFC import wizard**, plan export to CAD, luminaire-file (IES/LDT) import wizards, and report/PDF export (UI resource strings).
- `.evo` files are registered to open with `DIALux.exe "%1"`.
- The DIALux Terms of Use (29.01.2026) **prohibit decompiling and other reverse engineering and modification** (§5(4)), allow use only for the licensee's own business on one hardware (§5(1)), and are **silent about automation and APIs**.
- No public API, CLI, COM or scripting interface was found; the only extension types seen are manufacturer-catalog plugins.
- Five open-source DIALux MCP projects exist (all created Jun–Dec 2026, very young). Two approaches appear: UI Automation (Python/pywinauto) and native in-process access via a .NET startup hook (Go + C#), the latter built by third parties who describe using a reverse-engineering tool.
- No DIALux-specific tooling exists in your local projects; the Revit/Rhino/Isimpa/AutoCAD MCP projects offer reusable *patterns* (permissions, error/status contract, path confinement, solver wrapper) and `mcp`/`pydantic`/`pytest`/`ruff` are already installed.

## 2. What remains uncertain
- Whether DIAL permits GUI automation, in-process hooks, metadata inspection, or distribution of an automating product (licensing report §6 lists six questions).
- Whether DIALux's UI exposes usable UI Automation elements (never observed; **BLOCKED** — DIALux not running, agent shell cannot see the desktop).
- Fidelity of STF/IFC/DWG round-trips and whether results can be exported in a machine-readable format.
- Whether third-party claims (including "works on 5.14.1.2") hold; none were run.
- STF specification status (described as confidential by one source).

## 3. What cannot currently be achieved
- Any DIALux operation (open, create, edit, calculate, export) — nothing has been executed against DIALux.
- Legitimate use of in-process/native paths (decompilation-derived knowledge; unclear status of hooks).
- Reading calculation results programmatically — no confirmed source.
- Headless/CI/multi-machine execution (licence is single-hardware; GUI app).

## 4. Recommended approach
**Hybrid (D), staged: file-based exchange (A) as data plane + UI Automation (B) as control plane; native .NET (C) deferred behind Gate G-LEGAL.** Why: only A and B can be pursued with a defensible licensing position, they are testable with small experiments, and the bridge interface (`IDialuxBackend` + capability flags) keeps C optional. Details: `INTEGRATION_STRATEGY_COMPARISON.md`; decision recorded in ADR-0002 (now *accepted-provisional*) and ADR-0003.

## 5. Smallest experiment that proves the approach
**E-002 → E-004** (all read-only or file-level, on a disposable project made by you):
1. Create `scratch_phase1.evo` (one rectangular room, generic luminaire, no client data).
2. With it open, run `scripts\uia_dump.ps1` in your interactive PowerShell → proves process/window detection and whether the UI tree and AutomationIds are usable.
3. In DIALux use *Save STF file* then load it into a new project → proves the file route and shows what survives (no format specification assumed).
Success = main window + menus + project tree readable via UIA, and an STF round-trip that preserves room size/height. If it fails, B or A is demoted (see "what would change the recommendation").

## 6. What I need from you next
1. **Create the disposable project** and run the E-002 commands (or authorise me to launch DIALux on a copy and run the dump — your interactive session is needed).
2. **Decide on contacting DIAL** with the six questions (licensing report §6) — and/or confirm you have legal guidance; until answered, G-LEGAL stays closed (no hooks, no member-level assembly inspection, no use of decompilation-derived knowledge).
3. **Confirm ownership/licence of the sibling repos** you want reused (notably the proprietary `revit-ai-agent`).
4. Approve (or not) a sandboxed, read-only deeper review of go-dialux-mcp / mcp-dialux source; I did not clone or run any code.
