# ADR-0001: Repository licence

Status: **proposed — undecided**

## Context
Distribution model is not yet defined (private tool, open source, commercial). The code will interact with
proprietary DIALux software whose EULA has not been reviewed; it must not redistribute DIAL assemblies or manufacturer data.

## Decision
No licence is granted yet. `LICENSE` states "All rights reserved – licence undecided". Decide after: (1) EULA review,
(2) choosing distribution model, (3) auditing licences of planned dependencies (MCP SDK, ifcopenshell LGPL, ezdxf MIT, pywinauto BSD).

## Consequences
Others have no right to reuse the code until a licence is chosen. Candidates: MIT/Apache-2.0 (open), proprietary (commercial).
