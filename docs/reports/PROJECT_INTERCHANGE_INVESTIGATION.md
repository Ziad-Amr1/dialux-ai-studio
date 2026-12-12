# Project Interchange Investigation

Date: 2026-12-13 · Workstream 4. Labels: **[OBS]** observed locally (UI resource strings, file names, registry), **[CLAIM]** third-party, **[UNK]** unknown. **No file-format specification is stated here that was not observed; no STF/EVO grammar is asserted.**

## 1. Evidence sources used
1. UI resource dictionary `<install>\Media\Languages\StringResources.en-US.xaml` (5,746 entries): the menu/wizard/dialog texts the application will show **[OBS]**.
2. Presence of import/export assemblies (names only) **[OBS]**.
3. Windows registry file associations **[OBS]**.
4. Third-party READMEs **[CLAIM]**.
5. No DIALux project, STF, IFC, or DWG sample exists locally; none was opened.

## 2. Format matrix
| Format | Direction (evidence) | Info it can plausibly carry | Evidence | Limits / unknowns | Status |
|---|---|---|---|---|---|
| **STF** | **Import and export**: strings `FileActionOpenSTFString`="Load STF file", `FileActionSaveSTFString`="Save STF file", `FileTypeSTFString`="STF files", menu `_STF file...` under both Import and Export menus (menu placement inferred from the Import/Export key pairs) | Rooms (geometry), per-room physical parameters, luminaire markers, furniture/columns — **[CLAIM]** from third-party tools; not verified | `Dialux.ImportStf.dll`; UI strings | Specification described as *confidential* by one third-party repo **[CLAIM]**. Earlier web summaries stating that evo dropped STF are **contradicted** by the strings above. Luminaires arrive as dummy/placeholder types **[CLAIM]**; doors/windows/marginal zones manual **[CLAIM]**; multi-storey elevation not represented **[CLAIM]** | Import/export UI presence **verified-static**; content fidelity **UNVERIFIED** |
| **IFC** | **Import** wizard with content tree selection ("Content of the IFC file… Select which IFC content DIALux should import"), options incl. reflectance override; **Export** (`Dialux.Export.Interfaces` has IFC export types; `_IFC file...`) | Project/Site/Building/Storey/Space hierarchy (`Name_IfcProject/Site/Building/BuildingStorey/Space` strings), furniture objects; luminaires on export (unknown) | `ImportIfc`, `Export.Ifc.Implementation`, Xbim libs, UI strings | IFC objects for building equipment have "approximated results" calc option noted in strings; exported content/fidelity unknown | Presence verified-static; fidelity **UNVERIFIED** |
| **DWG** | **Import** as plan ("Load plan", "Plan (DWG)"), messages for unsupported AutoCAD versions, external references, 3D→2D projection | 2D/3D drawing underlay used for tracing rooms; not a BIM model | UI strings `MessageBoxDrawingImport*` | An underlay, not a room model; AutoCAD version limits | Presence verified-static |
| **DXF** | Plan import (`FileTypeDxfString`); **Export to new/existing file** ("Export to new file", "Export to existing file", "Reset modified coordinate system for export") under a "Plans/Dwg export tool" | Export of luminaire layout/plan geometry back into CAD drawings; DWG export reading in third-party tools (`dialux_read_export` **[CLAIM]**) mentions geometry, luminaire placements, result tables | UI strings; `dialux_read_export` claim | Which result data is in the CAD export is **UNVERIFIED** | partial |
| **DIALux project (`.evo`)** | Native save/open; registry open command `DIALux.exe "%1"` **[OBS]** | Everything | `Dial.Dialux.Document` association; `Dialux.Persistence*` assemblies | Container format unknown; one third-party project reads it using *original DIALux readers*, not by parsing. Do **not** parse by guesswork | open verified-static (registry only) |
| **DIALux 4 (`.dlx`)** | Import (`Dialux.ImportDlx4.dll`) | Legacy projects | assembly name | The `.dlx` extension is registered to another application on this machine, irrelevant | presence only |
| **LDT / IES / ULD luminaire data** | Import ("Import luminaire file…", "IES import wizard: Enter the missing properties of the imported luminaires", ODLS "select the product type") | Photometry for luminaires | UI strings, `LuminaireDataImport.dll` | Pro/"member" restrictions **[CLAIM]**; IES wizard needs manual property entry | presence verified-static |
| **Reports / PDF** | Output export strings (`ExportCompletedString`, report page selection import/export, Stimulsoft localization) | Calculation results in report pages | UI strings, Stimulsoft/ClosedXML libs | Excel/XML/CSV availability not confirmed (ClosedXML present = hint only [HYP]) | presence only |
| **Images / renderings** | Image export strings, raster import | Visualisation | UI strings | — | presence only |
| **Layout/report templates** | "Import layout": warning that *layout files may contain executable code* | Report layouts | `MessageBoxImportLayoutScriptWarning` | **Security**: never import untrusted layout files | [OBS] |

## 3. Questions each format must answer (all UNVERIFIED)
| Goal | STF | IFC | DWG/DXF | `.evo` | Report export |
|---|---|---|---|---|---|
| Create rooms/geometry | maybe (generic rooms) | maybe (IfcSpace) | underlay only | via UI | – |
| Luminaire placement | markers only [CLAIM] | unknown | export only | yes | – |
| Calculation results | no (assumed) | unknown | partly (export, [CLAIM]) | yes | **yes (primary candidate)** |
| Round-trip safety | unknown | unknown | one-way | n/a | one-way |

## 4. Smallest decisive experiments (require a user-made disposable project)
- **E-004 STF round-trip**: user builds a trivial one-room project, uses *Save STF*, then *Load STF* in a second new project. Record: what the saved file looks like (as observed; no spec claimed), what survived the import (room size, height, workplane, luminaires, reflectances).
- **E-005 IFC export/import**: same project → IFC export; inspect with a neutral IFC reader (`ifcopenshell` is not installed; do not add yet — a text viewer suffices for the spatial structure).
- **E-006 Calculation/report export**: run a calculation in the UI, export PDF (and any machine-readable format offered), record which numbers appear and in what format.
- **E-007 CAD export**: export plans to DXF; inspect layers/blocks.

Requirement before E-004..E-007: user-created project containing **no client data**, no manufacturer-restricted photometry (use a generic/placeholder luminaire).

## 5. Interim conclusions
- **Confirmed (static)**: this build contains STF, IFC, DWG/DXF, DLX4 import code and IFC export code, and UI texts for loading/saving STF and for IFC import/export.
- **Not confirmed**: any actual content fidelity or the existence of machine-readable *results* export.
- **Do not** write our own STF generator from third-party code until E-004 yields an STF produced by this build and the specification status is clarified with DIAL.
