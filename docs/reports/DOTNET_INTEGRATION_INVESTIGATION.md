# .NET Integration Investigation

Date: 2026-12-13 · Workstream 5 · **Metadata-level only. No assembly was loaded, no internal method invoked, no DIALux process started.** Labels: **[OBS]**, **[CLAIM]**, **[HYP]**.

> Scope restriction: per `LICENSING_INVESTIGATION.md` (§5(4) prohibits decompiling/"other kind of reverse engineering"), this phase used only file listings, version resources, signature status, `*.deps.json`/`runtimeconfig.json`, UI resource strings, and the **type-name-level** scan already performed in Phase 0 on five interface assemblies. No further member-level metadata dump (e.g. `MetadataLoadContext`) was performed. That step stays frozen until DIAL clarifies (question 4 in the licensing report).

## 1. Runtime & packaging [OBS]
| Item | Finding |
|---|---|
| Product build | 5.14.1.2 (all main EXEs) |
| Target | `net8.0`; frameworks `Microsoft.NETCore.App 8.0.0` + `Microsoft.WindowsDesktop.App 8.0.0` (`DIALux_x64.runtimeconfig.json`) |
| Hosting model | Framework-dependent: uses the machine's installed .NET 8 runtime (8.0.10/14/34 present) |
| Launcher | `DIALux.exe` and `DIALux_x64.exe` (both .NET apps; `DIALux.exe` likely chooses/launches x64 [HYP]) |
| Files | 428 DLLs: 143 `Dialux.*`, 36 `Dial.*`, 58 named `*Interfaces*` |
| Signing | Authenticode **Valid**, signer `DIAL GmbH, Lüdenscheid` on `DIALux_x64.exe` and sampled DLLs |
| Separate processes | `Dialux.ExtProcCalc.exe` (in `x64\`, 5.14.1.2) → the calculation engine runs **out-of-process**; `Dial.Logging.Process.exe`; `ServiceTool.exe`; `DIALuxLayoutEditor.exe` |
| Manifest depth | `*.deps.json` per assembly (one per module) — shows packaged dependencies only; the main app's `deps.json` has a single entry in `targets` (no useful graph) |
| Third-party (visible) | Stimulsoft (reports), Xbim (IFC), NCalc, ScottPlot, ClosedXML/DocumentFormat.OpenXml, RestSharp, Newtonsoft.Json, Azure.* |
| Sibling services | x86 `DialComService.exe`, `Dial.Data.Dispatcher.exe` (purpose **unknown**; not probed) |

## 2. Architecture visible from names [OBS names / HYP semantics]
- **Interface/implementation split**: for module X: `X.Interfaces.dll`, `X.dll`, `X.Factory.dll`; wired by `Dialux.ModuleManager*`. Interface assemblies observed for: ProjectData, ProjectDataService, Persistence, Import/Export, InteractionResultsHandling, InteractionProjectHandling, InteractionFileHandling, NormData, PluginTypes, StreetLighting.CalculationManager, etc.
- **Strings seen inside interface assemblies (Phase 0 scan)**: `ISceneCalculationManager`, `IResultsManager`, `ICalculationSettings`, `ICalculationProgress`, `IBatchCalculationProgress` (results/calculation); `IIfcExport`, `IIfcExportConfiguration` (export); `IManufacturerPlugin`, `ILuminaireProductDataSource`, `IDaylightSystemProductDataSource`, `IStandardFurniturePlugin`, `IPlugInCommunicator` (plugins).
- **Public/supported?** Nothing indicates a documented public surface. The assemblies are `public` by necessity of the DI split (interface assemblies must be referenced across modules), not by publication intent. **[HYP]**

## 3. The questions
| Question | Answer | Basis |
|---|---|---|
| Assembly dependencies / TFMs | All `net8.0`; mutual references among `Dialux.*`; third-party list above | [OBS] |
| Publicly visible types/methods | Type names only for 5 assemblies; **members not inspected** | [OBS], freeze |
| Internal interfaces & relations | Existence of project/calculation/persistence/import/export interfaces; relations not mapped | [OBS names] |
| Can a **separate .NET 8 process** communicate with DIALux? | **No documented endpoint found.** Candidates: (a) none verified, (b) named-pipe/IPC used internally by the app to its own calc process and logging process (they exist, unrelated to a public API), (c) `DialComService` (unknown, not probed), (d) UIA/Win32 (works from outside), (e) files (works) | [OBS]/[HYP] |
| Does integration require **in-process loading**? | For reading/writing the *live* project object graph: **yes** — a foreign process cannot reach another process's managed objects without an IPC server in that process. Third-party authors say the same: the "isolated host" in another process gets its **own** project graph and cannot see the desktop's project **[CLAIM]**. For *file-level* work, no. | [HYP]+[CLAIM] |
| Supported extension mechanism? | Only manufacturer/data-source plugin types (`IManufacturerPlugin`, product data sources, furniture plugin) — catalog content, not project control. A `PlugIns` folder exists (empty on this machine) **[OBS]**. No scripting host/COM/automation interface found. Report **layout** files "may contain executable code" per a UI warning → layouts are scriptable [OBS string], but that scripts reports, not projects (not investigated). | [OBS] |
| Official integration precedent | "DIALux Bridge for Autodesk Revit" (§7 of the Terms): a vendor-built, paid add-on exchanging planning results with Revit. Mechanism unknown (`ProxySettings.json` only). | [OBS] |

## 4. In-process techniques documented elsewhere (not performed here)
| Technique | Mechanism | Properties | Gate |
|---|---|---|---|
| **.NET startup hook** | `DOTNET_STARTUP_HOOKS=<assembly path>` env var on the *launched child process*; the runtime calls `StartupHook.Initialize()` before `Main`. Standard documented .NET host feature (no file in the install is modified). | Code from us runs inside DIALux; can expose IPC. Fragile to internal changes; risk to user data; effect on licence/protection unknown | **G-LEGAL** (clarify "modification" in §5(4)) |
| Assembly load into our own process (isolated host) | Our process loads the installed `Dialux.*` DLLs and constructs modules itself | Does not touch the running app; project graph is separate; needs deep knowledge of internal construction (typically obtained via decompilation) | **G-LEGAL** + legal-provenance of knowledge |
| `AppDomain`/CLR profiler/injection | Not considered (invasive) | — | rejected |

Observed in third-party code **[OBS from source read]**: the startup-hook approach is implemented exactly as above (activates only if `Environment.ProcessPath` is `DIALux_x64.exe`; `PipeOptions.CurrentUserOnly`; WPF dispatcher marshalling). See `OPEN_SOURCE_MCP_REVIEW.md`.

## 5. Conclusions
1. **Confirmed**: the app is .NET 8/WPF, modular, with internal interfaces for project data, calculations, persistence, import/export; an out-of-process calculation engine exists.
2. **No supported .NET automation API was found.**
3. A separate .NET 8 process **can** coordinate DIALux only by (i) file exchange, (ii) Win32/UIA, or (iii) an IPC server that someone injects into the DIALux process — the last is gated legally.
4. Because the calculation runs in `Dialux.ExtProcCalc.exe`, native results are produced by DIALux's own engine under all three paths; none needs a substitute solver.
5. Next metadata-level steps (only after clearance): dump members of `Dialux.InteractionResultsHandling.Interfaces` and `ProjectData.Interfaces` using `MetadataLoadContext` (no execution) → `docs/reports/`.
