# DIALux AI Studio

AI automation and MCP integration layer for **DIALux evo** â€” *pre-alpha; local lighting tools and stdio MCP server.*

> **Honest status:** the repository includes a stdio MCP server, local catalog/photometry tools, external lighting calculations, IFC material inspection, PDF report parsing, and a limited UIA bridge for status/version/mode selection/opening a working copy and submitting local photometry files through File > Import after confirmation. It does not yet create native calculation surfaces, place or aim luminaires, run native calculations, or export native reports automatically. Native DIALux writes remain unavailable until version-specific UI actions are verified.
> Facade calculations are external estimates; see [`docs/FACADE_LIGHTING_ENGINE_V1.md`](docs/FACADE_LIGHTING_ENGINE_V1.md) and [`docs/EVO_14_1_AUTOMATION_STATUS.md`](docs/EVO_14_1_AUTOMATION_STATUS.md).

## Target
Python MCP server + C#/.NET 8 DIALux bridge + DIALux evo, with geometry, lighting, QA and evidence engines.
Native DIALux calculations only.

## Layout
`docs/` documentation & ADRs · `src/` components · `tests/` · `scripts/` · `research/experimental/` isolated RE code ·
`logs/`, `artifacts/` (git-ignored output).

## Start here
1. [Roadmap](docs/IMPLEMENTATION_ROADMAP.md) 2. [Architecture](docs/SYSTEM_ARCHITECTURE.md) 3. [Feasibility audit](docs/TECHNICAL_FEASIBILITY_AUDIT.md)

## Run the MCP server

Install the MCP SDK and project parser dependency:

```powershell
python -m pip install 'mcp>=2,<3' jsonschema defusedxml
python scripts/run_dialux_mcp.py
```

The server uses stdio. It exposes only non-planned, non-file-writing registry handlers.
File-writing tools remain withheld until approval-token gating and path confinement are added.

## CLI
```powershell
python scripts/dialux_ai.py doctor                  # environment + DIALux detection + capabilities
python scripts/dialux_ai.py tools                   # list tool/status map
python scripts/dialux_ai.py detect                  # local DIALux install/process probe
python scripts/dialux_ai.py inspect project.evo     # .evo container inventory (JSON)
python scripts/dialux_ai.py report light.pdf        # parse native DIALux PDF report
python scripts/dialux_ai.py summary project.evo light.pdf
python scripts/dialux_ai.py capture project.evo light.pdf -o artifacts/run1
python scripts/dialux_ai.py catalog ./my_photometry # load local .ldt/.ies (no downloads)
python scripts/dialux_ai.py propose 10 8 --surface exterior --strategy exterior_street
python scripts/dialux_ai.py call design_propose_layout --arguments-file args.json
python scripts/dialux_ai.py ui --action status      # Windows interactive desktop only
python scripts/run_dialux_mcp.py                  # stdio MCP server
python scripts/dialux_ai.py call dialux_import_luminaire_file --arguments-file import-luminaire.json
# MCP: bim_inspect_ifc_materials / bim_propose_material_plan inspect IFC materials
# MCP: dialux_evo_version checks the running DIALux build (read-only)
# Luminaire import JSON requires file_path + user_confirmed=true; process_id is optional.
# Inspect IFC materials and current explicit reflectance values (read-only)
python scripts/dialux_ai.py call bim_inspect_ifc_materials --arguments '{\"ifc_path\": \"C:/projects/model.ifc\"}'
# Produce an approval-only material/reflectance proposal (no changes are applied)
python scripts/dialux_ai.py call bim_propose_material_plan --arguments-file materials-review.json
```

Lighting-engine scope: local photometry catalog, tagged requirements, interior/exterior
placement **proposals**, and an external facade vertical-illuminance engine. RGB GLDF packages
require measured channel photometries and SPDs. The supported DIALux handoff uses IFC/GLDF
file exchange plus guarded local UI actions; calculation execution remains manual and native
DIALux report PDFs are read back with provenance. Results are never mislabelled as native
DIALux calculations.

## Reproduce the environment audit (read-only)
```powershell
powershell -NoProfile -File scripts/inspect_dialux_install.ps1
powershell -NoProfile -File scripts/validate_repo.ps1
```

## License
MIT ? see [LICENSE](LICENSE). Note: this license covers original code in this repo; DIALux/DIAL and their assets remain property of their respective owners.
