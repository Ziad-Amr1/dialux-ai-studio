# Owner-run experiments E-002 and E-003

These two experiments require the user's interactive Windows desktop. Run them locally in the same Windows session in which DIALux evo is visible. The AI/CI environment must not attempt to cross desktop or session boundaries.

## Safety prerequisites

1. Use a disposable project copy created specifically for these experiments.
2. Close the original project in DIALux before beginning. Do not pass a path from the live DIALux Projects folder.
3. Keep the source project untouched. Record its SHA-256 before copying, then verify it remains unchanged after the experiment.
4. Use the DIALux executable already installed on the workstation. Do not install, patch, inject into, or bypass licensing.
5. Do not click menu commands during E-002. E-003 only launches the supplied disposable copy; do not save it.
6. Review output logs for personal paths/project titles before sharing or committing them.

## E-002 — Read-only UI Automation tree dump

Script: scripts/uia_dump.ps1

Run from a normal PowerShell window in the same interactive user session as DIALux:

    New-Item -ItemType Directory -Force artifacts/owner-experiments/E-002 | Out-Null
    powershell -NoProfile -File scripts/uia_dump.ps1 -ProcessName DIALux_x64 -MaxDepth 6 -MaxNodes 1500 -OutFile artifacts/owner-experiments/E-002/uia-tree.txt

The script reads UI Automation properties only. It does not invoke controls, set values, select modes, or send input.

Expected evidence: process ID, top-level window count, window title, and a bounded tree of names/control types/AutomationIds/patterns.

Record: DIALux build/version, Windows version, whether the project is open, command exit code, output file, node count, and whether a top-level window was found.

Interpretation: a non-empty tree is evidence only that the UIA tree was visible in that run. It does not prove that any control is safe or reliable to invoke.

## E-003 — Launch a disposable working copy

Script: scripts/run_owner_e003.ps1

First identify the actual executable path in DIALux's installation folder and the absolute path to a disposable .evo copy. Then run:

    New-Item -ItemType Directory -Force artifacts/owner-experiments/E-003 | Out-Null
    powershell -NoProfile -File scripts/run_owner_e003.ps1 -ExecutablePath "C:\Program Files\DIAL GmbH\DIALux\DIALux_x64.exe" -WorkingCopy "C:\path\to\scratch_phase1.evo" -WaitSeconds 20 -OutFile "artifacts/owner-experiments/E-003/result.json"

The script refuses a project under a DIALux Projects path, records the working-copy hash, launches the executable with that file path, waits without clicking UI controls, and records process/window observations. It does not save or modify the project intentionally; compare the post-run hash to the recorded pre-run hash.

Expected evidence: executable path/version, working-copy path/hash, process IDs before/after, visible main-window titles where available, elapsed wait, start errors, and post-run hash.

Record manually: any first-run/licence/open dialogs, whether DIALux opened the intended copy, whether another DIALux process was reused, observed timing, and whether the project displayed an unsaved/dirty indicator. Do not dismiss dialogs automatically.

## Result submission

Return:
- E-002/uia-tree.txt
- E-003/result.json
- DIALux build/version and Windows version
- A short note answering the manual observations above
- The original project hash before and after, without sharing the project file itself

The result is UNVERIFIED until the owner supplies evidence. Record failures and partial results as-is; do not infer successful opening from a process launch alone.
