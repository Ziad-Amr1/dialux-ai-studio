# DIALux AI Studio

AI automation and MCP integration layer for **DIALux evo** — *pre-alpha; local lighting tools and stdio MCP server.*

> **Honest status:** the repository includes a stdio MCP server, local catalog/photometry tools, external horizontal and facade calculations, facade layout proposals, bounded external aim-point optimization, editable external lighting plans, IFC material inspection and native PDF report parsing. Its UIA bridge can inspect DIALux, select captured allow-listed tool tabs, open a disposable working copy and submit a local photometry file through File > Import when catalog-import is enabled. An opt-in native calculation action can press the uniquely identified calculation button on an exact-path-verified working copy and observe a possible disabled-to-enabled button lifecycle; this does **not** verify successful calculation or native result values. It still cannot place or aim luminaires in the DIALux 3D scene, create native calculation surfaces, or export native reports automatically.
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
placement proposals, facade layout generation, external facade vertical-illuminance
calculation, and bounded facade aim-point optimization against explicit targets. The facade
optimizer changes aim points only; it does not change fixture positions or write to DIALux.
RGB GLDF packages require measured channel photometries and SPDs. The supported DIALux
handoff uses IFC/GLDF file exchange plus guarded local UI actions. Native calculation-button
invocation is opt-in and reports only the UI lifecycle signal; result verification still
requires the native DIALux report. Results are never mislabelled as native DIALux calculations.

## Reproduce the environment audit (read-only)
```powershell
powershell -NoProfile -File scripts/inspect_dialux_install.ps1
powershell -NoProfile -File scripts/validate_repo.ps1
```

## License
MIT ? see [LICENSE](LICENSE). Note: this license covers original code in this repo; DIALux/DIAL and their assets remain property of their respective owners.
