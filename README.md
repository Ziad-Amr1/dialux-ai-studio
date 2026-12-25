# DIALux AI Studio

AI automation and MCP integration layer for **DIALux evo** — *pre-alpha; local lighting tools and stdio MCP server.*

> **Honest status:** the repository includes a stdio MCP server, local catalog/photometry tools, external lighting calculations, IFC material inspection, PDF report parsing, and a limited UIA bridge for status/version/mode selection/opening a working copy and submitting local photometry files through File > Import when the local catalog-import policy is enabled. It can create and edit external lighting plans (place, move, rotate, aim), and has an opt-in, not yet verified trigger for the native calculation button. It does not yet create native calculation surfaces, place or aim luminaires in the DIALux 3D scene, or export native reports automatically. Native DIALux writes remain unavailable until version-specific UI actions are verified.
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

Install the project in editable mode (including the CLI entry point):

```powershell
python -m pip install -e .
dialux-ai doctor
dialux-ai tools
```

Start the stdio MCP server:

```powershell
python scripts/run_dialux_mcp.py
```

For development and tests, install `python -m pip install -e ".[dev]"`.

The server uses stdio. Read-only and session actions run automatically. File-writing tools are
available through the shared dispatcher only when their outputs are new files inside the
configured `DIALUX_AI_WORKSPACE`. The original-project override is disabled. Set the workspace
before using generated-file or working-copy tools; DIALux launch and global catalog import
remain opt-in local actions.

## CLI
After installation with `pip install -e .`:
```powershell
dialux-ai doctor                  # environment + DIALux detection + capabilities
dialux-ai tools                   # list tool/status map
dialux-ai detect                  # local DIALux install/process probe
dialux-ai inspect project.evo     # .evo container inventory (JSON)
dialux-ai report light.pdf        # parse native DIALux PDF report
dialux-ai summary project.evo light.pdf
dialux-ai capture project.evo light.pdf -o artifacts/run1
dialux-ai catalog ./my_photometry # load local .ldt/.ies (no downloads)
dialux-ai propose 10 8 --surface exterior --strategy exterior_street
dialux-ai call design_propose_layout --arguments-file args.json
dialux-ai ui --action status      # Windows interactive desktop only
python scripts/run_dialux_mcp.py                  # stdio MCP server
dialux-ai call dialux_import_luminaire_file --arguments-file import-luminaire.json
# MCP: bim_inspect_ifc_materials / bim_propose_material_plan inspect IFC materials
# MCP: dialux_evo_version checks the running DIALux build (read-only)
# File-writing tools require DIALUX_AI_WORKSPACE; outputs must be new files inside it.
# Luminaire import requires DIALUX_AI_ALLOW_CATALOG_IMPORT=1; set process_id if multiple DIALux instances run.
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
