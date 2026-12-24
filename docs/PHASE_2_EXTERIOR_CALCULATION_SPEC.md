# Phase 2 — Exterior Lighting, Photometric Calculation & Luminaire Configuration

Status: implementation specification for `feature/exterior-calculation-and-luminaire-config`.
Base: `fac6f9cc10956f36bd4c429d3065010ccc34b184`.

## Goal

Turn the current layout proposer into a trustworthy lighting-design workflow. Keep external calculations explicitly distinct from calculations executed by DIALux evo. Do not claim native DIALux calculation unless a verified backend actually opens a disposable project, configures it, runs calculation, and reads the resulting report.

## 1. Local manufacturer catalog discovery

Add a read-only catalog discovery service. It may scan only explicitly selected roots and known user-level catalog locations, never the whole system drive by default.

Candidate roots (Windows; each must be checked for existence and surfaced to the user):
- User-selected folder(s).
- `%PUBLIC%\\Documents` and `%USERPROFILE%\\Documents` manufacturer/DIALux folders.
- `%PROGRAMDATA%\\DIALux` and `%APPDATA%\\DIALux` if present.
- DIALux manufacturer plugin/catalog directories discovered from installed application metadata.

Requirements:
- Support recursive `.ldt` and `.ies` discovery with configurable depth/file limits.
- Never download, scrape, copy, or redistribute manufacturer catalog files.
- Keep canonical source paths and SHA-256 fingerprints; do not copy source files into the repository.
- Deduplicate by content hash while retaining all discovered paths.
- Report inaccessible folders, malformed files, duplicate files, and scan limits.
- User must explicitly select/approve roots before scanning.
- Add CLI: `catalog discover --root <path> [--root <path>]` and `catalog load <path>`.

## 2. Photometry parsing

The existing catalog parser reads only partial headers. Extend it into validated photometric records.

IES LM-63:
- Parse version, TILT, lamp count, lumens/lamp, candela multiplier, vertical/horizontal angle counts, photometric type, units, dimensions, ballast factor, input watts, angle arrays and candela table.
- Validate all counts and array lengths before accepting a record.
- Apply candela multiplier exactly once.
- Support TILT=NONE first. For external tilt files, return an explicit unsupported/partial result until implemented.
- Preserve original file path and SHA-256; do not rewrite source data.

EULUMDAT LDT:
- Parse the complete standardized field sequence, including symmetry, C-planes, gamma angles, luminous flux, dimensions, lamp/gear data, and intensity table.
- Validate expected array sizes and reject truncated or malformed records.
- Do not infer CCT/CRI if absent from the photometry file or manufacturer metadata.

Photometry records must expose a normalized candela lookup interface with documented angle conventions and interpolation. Add fixtures made from synthetic data only.

## 3. Luminaire configuration model

Add a separate configuration/variant model. Do not mutate the source IES/LDT file.

Fields:
- photometry_id / source_hash
- quantity
- mounting_height_m
- tilt_deg, rotation_deg
- dimming_fraction (0..1)
- luminous_flux_override_lm (optional, validated)
- power_override_w (optional, validated)
- cct_k (optional; e.g. 2200–6500 K, but range should be configurable by product)
- cri (optional)
- beam_angle_deg (metadata only unless a matching photometric distribution exists)
- light_color_mode: white | rgb
- rgb_hex (only when light_color_mode=rgb)
- notes and provenance

Important physics rules:
- CCT is a property/variant of the source; changing it must select a real matching manufacturer variant when available. Do not pretend that editing a number changes the underlying spectrum.
- RGB façade lighting requires spectral/RGB channel data or a validated color-mixing model. A white-light IES file alone cannot predict RGB output.
- Dimming may scale intensity only when the driver/photometry assumptions support it; flag this as an assumption.
- Beam angle is descriptive unless the photometric distribution itself is replaced by a matching file.
- Changing flux or power overrides must be explicit and recorded as user overrides, not manufacturer facts.

## 4. External photometric calculation engine

Implement a separate, testable point-by-point engine using actual parsed candela distributions. For each calculation point and luminaire:
- Transform world coordinates into luminaire-local coordinates using position, tilt and rotation.
- Compute distance and incidence angle.
- Interpolate luminous intensity from the photometric distribution.
- Compute direct illuminance using the inverse-square law and cosine law for the receiving plane.
- Sum contributions from all luminaires.
- Support horizontal calculation grids first; vertical/facade planes may follow with independent tests.
- Apply maintenance factor only as an explicit project input.
- Do not silently model interreflection, daylight, obstructions, surface reflectance, glare, or atmospheric effects. List omitted effects in every result.

For a calculation grid report:
- E_avg, E_min, E_max (lux)
- Uniformity U0 = E_min / E_avg
- point count, grid spacing, plane height, maintenance factor
- connected load (W), LPD (W/m²), luminaire count
- per-luminaire and total contribution where practical
- warnings for invalid photometry, missing metadata, excessive spacing, and incomplete model assumptions

Do not calculate UGR from this engine unless a validated glare method and all required observer/room/luminaire inputs are implemented. Do not label this simplified engine as EN 13201 road compliance or a certified DIALux result.

## 5. Exterior and road-lighting workflows

Add typed exterior project geometry:
- site/road rectangular or polygon calculation area
- road width, carriageway/footpath zones, pole offset, pole height, spacing, staggered/opposite arrangement
- luminaire tilt/rotation and mounting orientation
- calculation grid spacing and plane height
- optional obstructions as future work

Support:
- area/flood lighting
- pathway and pedestrian lighting
- road/street preliminary calculations
- façade/wall-wash proposals (calculation on vertical plane is a separate capability)

For road projects, keep EN 13201 class selection as a user-supplied target and record the exact edition/class. Report the metrics the engine actually computes. Do not claim full road-standard compliance unless all required luminance, glare, surround, and uniformity calculations are implemented and validated.

## 6. DIALux backend integration

Keep the existing `IDialuxBackend` capability boundary and ADR-0002 strategy:
- File-exchange backend first where a documented, verified interchange format is available.
- UI Automation backend only through allow-listed, version-specific actions and a disposable copy.
- No private reflection, generic method invocation, process injection, or decompilation-based bridge.
- Every write requires: project copy, backup, preview/dry-run, explicit approval token, action log, and rollback plan.
- Native calculation tool must return `CAPABILITY_UNSUPPORTED` until an integration test proves the complete workflow on the installed DIALux build.

## 7. MCP tools to add

Read/proposal/calculation tools:
- `catalog_discover_local`
- `catalog_load_local` (extend response with photometry completeness)
- `catalog_search`
- `luminaire_configure_variant`
- `design_propose_exterior_layout`
- `design_calculate_external`
- `design_compare_variants`
- `design_validate_targets`

Gated native DIALux write tools:
- `dialux_apply_luminaire_config`
- `dialux_apply_exterior_layout`
- `dialux_configure_calculation`
- `dialux_run_calculation`
- `dialux_export_results`

All tools must return provenance, assumptions, warnings, request_id, and a truthful capability status.

## 8. CLI commands

Examples (final syntax may follow existing CLI conventions):
```powershell
python scripts/dialux_ai.py catalog discover --root "$env:PUBLIC\\Documents"
python scripts/dialux_ai.py catalog load "C:\\Lighting\\Manufacturer"
python scripts/dialux_ai.py exterior propose --width 12 --length 60 --road-width 7 --pole-height 8 --spacing 25
python scripts/dialux_ai.py luminaire configure --photometry-id <id> --cct 4000 --dimming 0.8
python scripts/dialux_ai.py calculate external --project examples\\road-lighting.json --out artifacts\\road-calc.json
```

## 9. Required tests and acceptance criteria

- Parser tests for valid, malformed, truncated and unsupported IES/LDT files.
- Known-angle candela lookup and interpolation tests.
- Coordinate transform tests for tilt/rotation.
- Inverse-square and cosine-law calculation tests against hand-computed synthetic cases.
- Multi-luminaire superposition tests.
- Grid statistics tests for average/min/max/U0.
- LPD, dimming and maintenance-factor tests.
- Catalog discovery tests using temporary directories; no real manufacturer files in CI.
- CCT/RGB validation tests proving metadata overrides never rewrite photometry.
- MCP tests verifying external calculation is labeled `external-photometric-calculation` and native DIALux calculation remains gated until proven.
- Ruff, mypy (where configured), pytest, and repository validation must pass.

## Non-negotiable honesty boundary

A proposal is not a calculation. An external point-by-point estimate is not a DIALux calculation. A DIALux calculation is not standards certification by itself. Each result must say which engine produced it, what data was used, what assumptions were made, and what effects were omitted.
