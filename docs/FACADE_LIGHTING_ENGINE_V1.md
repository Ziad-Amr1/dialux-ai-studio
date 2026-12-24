# Facade Lighting Engine — Implementation Status

Branch: `feature/facade-lighting-engine-v1`

## What is implemented in this branch

### Facade geometry and placement
- Rectangular vertical facade plane with width, height, world origin, azimuth and grid spacing.
- Each luminaire has a world-space mounting point and explicit aiming target.
- Supported luminaire intent labels: `wall_washer`, `grazing`, `floodlight`, `linear`.
- The labels classify design intent; they do not synthesize an optic. Distribution always comes from the supplied photometry.

### Photometry and vertical calculation
- Reads local IES LM-63 files through the existing strict `TILT=NONE` parser.
- External point-by-point direct vertical illuminance on a configurable facade grid.
- Uses Type-C photometry, inverse-square distance, facade incidence cosine, dimming, quantity and maintenance factor.
- Reports average, minimum, maximum, min/average uniformity, sampled grid and configurable peak-to-average hotspot flags.
- Emits source file/provenance and limitations in the result.

### Local catalog intelligence
- Searches and filters user-supplied local IES/LDT files by name, manufacturer, format, known flux and known power.
- Ranks by known efficacy, flux, power or name.
- Does not invent missing fields or contact manufacturer websites.
- Existing LDT support is currently catalog/header metadata only; the facade calculation engine consumes IES Type-C files.

### Agent efficiency and handoff
- Added `AgentWorkflowSession` as an orchestration adapter with compact pre-model context, concise tool-result recording, checkpoint updates and capability/human-handoff routing.
- Preserves provenance, warnings and artifact references in the compact event stream.
- The repository has no model-provider loop or persistent orchestrator to wire this adapter into. Therefore actual prompt interception, cross-process checkpoint persistence and measured token reduction remain integration work. The adapter is ready for the host orchestrator, but this branch does not claim that model calls are already being intercepted.

## MCP tools added

### `design_calculate_facade` (partial)
Example arguments:

```json
{
  "facade": {
    "name": "South elevation",
    "width_m": 18,
    "height_m": 9,
    "origin_x_m": 0,
    "origin_y_m": 0,
    "origin_z_m": 0,
    "azimuth_deg": 0,
    "grid_spacing_m": 0.5
  },
  "maintenance_factor": 0.8,
  "hotspot_threshold_ratio": 1.5,
  "luminaires": [
    {
      "ies_path": "C:/Photometry/wallwasher.ies",
      "luminaire_type": "wall_washer",
      "x_m": 2,
      "y_m": 0,
      "z_m": 8.5,
      "aim_x_m": 0,
      "aim_y_m": 0,
      "aim_z_m": 4.5,
      "dimming": 1,
      "quantity": 1,
      "cct_k": 3000,
      "product_id": "vendor-model-reference"
    }
  ]
}
```

The returned `vertical_lux` grid is an external calculation. `cct_k` and `rgb_hex` are metadata only; no spectral rendering or RGB colour-mixing simulation is performed.

### `catalog_search_local` (implemented)
Requires a path to a local folder or photometry file. Optional filters: `query`, `manufacturer`, `format`, `min_flux_lm`, `max_power_w`; sort by `name`, `efficacy`, `flux` or `power`.

## Important engineering limits

1. **No verified wall-washer optic model:** wall washer, grazer, floodlight and linear are intent labels. Asymmetric beam behaviour is only as reliable as the actual vendor IES data and the correctness of its C0 orientation.
2. **IES only for calculation:** only Type-C `TILT=NONE` photometry is currently consumed by the vertical engine. LDT parsing is not connected to vertical calculations.
3. **C-plane orientation:** the local C0 frame is derived deterministically from the aim vector. Manufacturer-specific orientation conventions must be checked against the photometric report. Do not sign off a project from an unverified orientation.
4. **No reflected light:** no facade reflectance, interreflection, glazing, obstruction, daylight, surface luminance, glare, spill-light or environmental impact model.
5. **Hotspots:** current flags are a configurable peak-to-average screening heuristic, not a standardised scalloping/glare test.
6. **Colour:** CCT/RGB fields are descriptive metadata. IES intensity data does not supply a spectral power distribution, so RGB appearance cannot be calculated from these fields.
7. **No native DIALux writes or runs:** `dialux_apply_facade_design` and existing write/run tools remain blocked with `CAPABILITY_UNSUPPORTED`. No native DIALux result is claimed.

## Development sequence and status

| Phase | Scope | Status |
|---|---|---|
| 1 | Agent efficiency / handoff adapter | Adapter added; actual model-orchestrator integration pending |
| 2 | Exterior photometry / vertical plane | Facade vertical direct-light engine added; full IES symmetry, LDT calculation and photometry validation pending |
| 3 | Facade Lighting Engine | First external calculation slice implemented; optical validation and advanced diagnostics pending |
| 4 | Manufacturer catalog intelligence | Local IES/LDT indexing and filtering implemented; online/local-market manufacturer discovery pending |
| 5 | Native DIALux execution | Not implemented; requires installed DIALux, supported automation bridge, disposable project and verified read-back |

## Required verification before design use

Run in the repository's Python 3.11+ environment:

```bash
python -m pytest -q
python -m ruff check src tests/unit
```

Then validate at least:
- a symmetric Type-C test luminaire with a known reference result;
- a vendor asymmetric wall-washer IES file with its C0 orientation documented;
- a grazer and floodlight from real vendor photometry;
- grid refinement convergence and a manual independent spot-check;
- a separate DIALux project comparison once the native bridge exists.

The GitHub content API does not execute code. Until CI or a local run reports success, test status is **not run / unverified**.
