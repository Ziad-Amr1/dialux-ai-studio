# Facade Lighting Engine — Merge-Ready Implementation

Branch: `feature/facade-lighting-merge-ready-v2`

## Capability status

| Capability | Status | What the code actually does |
|---|---|---|
| Hotspot detection | Implemented screening | Local maxima must exceed both global-average and neighbourhood-prominence thresholds. Coordinates and ratios are returned. This is not a glare/scalloping standard. |
| Wall washer / grazing / floodlight | Photometry-driven | Each type uses its own supplied IES distribution, aiming vector, mounting coordinates and measured beam summary. The type label does not fabricate an optic. |
| Linear lighting | Implemented layout analysis | Uses explicit individual fixture coordinates and reports spacing and spacing variation. Quantity does not generate a row of fixtures. |
| RGB facade preview | Implemented, approximate | Relative additive sRGB preview weighted by calculated photopic lux at each facade grid point. It is visual guidance, not spectral/colorimetric rendering. |
| RGB native luminaire data | Implemented GLDF export | Creates an offline GLDF package with three measured channel photometries and three measured spectral power-distribution files. No spectra are synthesized. |
| Native DIALux workflow | Partial, file exchange + guarded UIA | Validates IFC and GLDF packages, creates a handoff manifest, opens a hash-verified working copy and can select allow-listed UI modes. It does **not** place luminaires, start a calculation, export a report or read results automatically. |

## 1. Hotspot detection

`calculate_facade_grid` accepts:
- `hotspot_threshold_ratio` (default 1.8 × facade-grid average)
- `hotspot_local_prominence_ratio` (default 1.25 × local-neighbour mean)

The engine flags local maxima only when both thresholds are satisfied. The result includes:
- `hotspot_count`
- `hotspot_points` with X/Z, lux, global peak-to-average and local prominence
- a `hotspot` boolean on each grid point

This is a configurable screening method. It does not certify glare, scalloping, visual comfort or a lighting standard.

## 2. Wall washer, grazing, floodlight and linear

All four intent labels are supported. The actual distribution always comes from the supplied IES Type-C photometry; no generic beam is substituted.

Per-fixture output includes:
- measured peak mean candela
- peak vertical angle
- vertical half-peak span
- horizontal C-plane coverage/count
- C0/C180 asymmetry ratio when both measured planes exist

Per-type output includes fixture count, average/minimum/maximum vertical contribution, U0 and source photometry references. Linear fixtures additionally report their actual mounting positions, mean spacing and spacing coefficient of variation.

**Important:** mounting and aiming are explicit coordinates. A `quantity` value scales one fixture's contribution; it does not create multiple positions. A linear row must contain one fixture record per actual mounting point.

## 3. RGB facade preview and measured RGB luminaire package

### Approximate facade preview

When every fixture has an `rgb_hex`, the result includes `rgb_preview_grid`. It combines fixture RGB command values using their calculated photopic-lux contributions and returns a relative sRGB preview.

It is deliberately not described as colorimetry: RGB codes plus IES candela tables do not describe the emitted spectral power distribution (SPD), surface reflectance, or camera/display response.

### Native RGB luminaire package

MCP tool: `facade_build_rgb_gldf`.

It requires exactly three channels (Red, Green, Blue), each with:
- a real local `.ies` or `.ldt` photometry file
- a measured SPD text file with wavelength/intensity pairs
- a rated channel luminous flux

The builder creates a `.gldf` ZIP container containing `product.xml`, local photometry and local spectrum files. It validates ZIP layout, XML well-formedness, file references and channel references. It does not currently perform official GLDF XSD validation or a DIALux import test; those remain integration checks.

Example tool arguments:

```json
{
  "output_path": "C:/Lighting/Exports/rgb-wallwasher.gldf",
  "manufacturer": "Manufacturer name from the supplied product",
  "product_number": "PRODUCT-001",
  "product_name": "RGB Wall Washer",
  "rated_input_power_w": 90,
  "channels": [
    {
      "name": "Red",
      "photometry_path": "C:/Lighting/R.ies",
      "spectrum_path": "C:/Lighting/R.txt",
      "rated_luminous_flux_lm": 300
    },
    {
      "name": "Green",
      "photometry_path": "C:/Lighting/G.ies",
      "spectrum_path": "C:/Lighting/G.txt",
      "rated_luminous_flux_lm": 450
    },
    {
      "name": "Blue",
      "photometry_path": "C:/Lighting/B.ies",
      "spectrum_path": "C:/Lighting/B.txt",
      "rated_luminous_flux_lm": 100
    }
  ]
}
```

Do not use guessed or synthetic SPDs for a real product. The three channel photometries and spectra must correspond to the actual fixture/channel data.

## 4. Native DIALux bridge

### Supported preparation path

MCP tools:
- `dialux_prepare_import_handoff`: validates an IFC file and any GLDF packages, then writes a JSON checklist.
- `dialux_open_working_copy`: opens a copy of an existing `.evo` project through the repository's allow-listed Windows UI Automation bridge. It requires `user_confirmed=true`.
- `dialux_select_mode`: selects an allow-listed DIALux mode after confirmation.
- `dialux_ui_status`: reads process/window status from the current interactive Windows session.
- `dialux_ui_dump`: captures a bounded, read-only UI control tree so a Calculate-button action can be designed from the exact installed build rather than guessed.
- `dialux_read_native_report`: parses a PDF exported by DIALux evo and preserves native-report provenance.
- `dialux_launch`: launches a supplied executable after confirmation, but does not open a project or run a calculation.

The supported handoff sequence is:
1. Import the IFC building model in DIALux evo.
2. Import the GLDF RGB luminaire package into the luminaire workflow.
3. Place luminaires and set actual mounting/aiming.
4. Run the calculation in DIALux evo.
5. Export the native DIALux report and lighting model IFC.
6. Return the exports for report parsing and independent verification.

### What remains unautomated

- Importing IFC/GLDF into an already-running DIALux session
- Automatic placement/aiming of facade luminaires
- Triggering the native calculation
- Rendering/report export
- Reading native result values directly from the running application

The existing UIA script intentionally has no generic click action. It only supports status, mode listing, bounded UI tree dump, selecting allow-listed modes and opening a working copy. Adding a Calculate-button recipe requires a real UI tree/AutomationId capture and a test on the exact installed DIALux build in the user's interactive Windows session. CI does not have the licensed desktop application and cannot prove this integration.

The repository has not established a supported public calculation API. Use the official IFC/GLDF file-exchange workflow rather than reverse-engineering private assemblies.

## 5. MCP capability names

| Tool | Status | Notes |
|---|---|---|
| `design_calculate_facade` | partial | External direct vertical illuminance, not native DIALux |
| `facade_build_rgb_gldf` | implemented | Requires real photometry + measured SPD for R/G/B |
| `dialux_prepare_import_handoff` | implemented | IFC + GLDF validation and handoff manifest |
| `dialux_open_working_copy` | partial | Local interactive Windows session only |
| `dialux_select_mode` | partial | View/mode selection only |
| `dialux_ui_status` | partial | Read-only local UI/process status |
| `dialux_ui_dump` | partial | Bounded read-only control-tree capture for local UIA discovery |
| `dialux_read_native_report` | implemented | Read-back of user-exported native DIALux PDF |
| `dialux_run_calculation` | planned / blocked | No verified native calculation trigger |

## 6. Verification

The repository CI runs:
- `python -m ruff check scripts src tests/unit`
- `python -m pytest -q`

Unit tests cover hotspot detection, photometry-derived type analysis, RGB preview, GLDF container creation/reference validation, IFC handoff validation and confirmation gates.

A passing CI run proves the Python code and synthetic fixtures pass. It does **not** prove:
- official GLDF XSD acceptance
- import into the user's installed DIALux build
- successful native calculation
- matching native DIALux results

Before using this for a real facade design, validate with vendor asymmetric wall-washer IES/LDT data, vendor channel SPDs, a DIALux import test and a native report/IFC read-back.

## Official format references

- DIALux GLDF multi-channel light sources and custom spectra: https://gldf.io/docs/tools-dev/dialux/
- GLDF RGB channel and spectrum references: https://gldf.io/docs/structure/light-sources/
- GLDF spectrum file structure: https://gldf.io/docs/structure/spectrums/
- DIALux IFC import/export and GLDF file exchange context: https://evo.support-en.dial.de/support/solutions/articles/9000073195-stf-data-exchange


## 7. Merge readiness

- Working branch: `feature/facade-lighting-merge-ready-v2`
- Target: `main`
- The branch was created from the current `main` tip after the earlier feature work had already landed there. It is not based on an older feature branch.
- The current compare check reports `behind_by = 0`; no main commits need to be merged into this branch before review.
- Keep the PR as the review gate. Do not merge until the latest PR head has green Windows CI and the owner has reviewed the capability limitations.
- A squash merge is preferred to keep the 40+ small file-edit commits out of the mainline history.
