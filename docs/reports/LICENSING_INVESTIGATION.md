# Licensing Investigation

Date: 2026-12-13 · Scope: Workstream 1 · Evidence labels: **[OBS]** observed locally, **[CLAIM]** third-party statement, **[HYP]** hypothesis.

> **Not legal advice.** This is a technical reading of the terms found on this machine. Where wording is ambiguous it is marked **UNCLEAR**; resolving those points requires DIAL GmbH or qualified counsel.

## 1. Documents located [OBS]
| Document | Location | Notes |
|---|---|---|
| DIALux Terms of Use (EN/DE), dated 29.01.2026 | `<install>\License\License_EN_v1.html`, `License_DE_v1.html` | The only end-user licence found. Titled "Terms of Use", not "EULA". Governing law: Germany; jurisdiction Lüdenscheid (§13). |
| Third-party licences | `<install>\License\ThirdPartyLicenses.txt` (≈2.2 MB) | Not reviewed line-by-line; governs embedded OSS components (e.g. Xbim, Newtonsoft.Json) separately (§6). |
| DIAL Communication Framework notices | `C:\Program Files (x86)\DIAL GmbH\DIAL Communication Framework\3rdpartylicense_*.txt` | Third-party notices only. |
| Online copy referenced by a third-party repo | `evo.support-en.dial.de/.../dialux-terms-of-use` | **[CLAIM]**, not fetched. |

The full text is not copied into this repository (DIAL copyright); section numbers below refer to the local file.

## 2. Findings by topic

| Topic | What the terms say [OBS] | Reading | Status |
|---|---|---|---|
| **Reverse engineering / decompiling** | §5(4): customer may not modify the software; "resetting of program codes provided by DIAL into other code forms (decompiling) and other kind of reverse engineering of the various production stages of the software are not permitted." | Decompiling and RE are expressly prohibited. | **RESTRICTED** |
| **Internal assembly inspection** | Not addressed explicitly. Listing file names, file versions, `deps.json`/`runtimeconfig.json`, UI resource strings (plain XAML) is ordinary file inspection. Extracting type names from DLL bytes or dumping members via metadata sits in a grey zone relative to "other kind of reverse engineering". | The 5 strings-scan passes already done in Phase 0 (type *names* of 5 interface DLLs) are arguably at the mild end, but **we will stop at that level** until DIAL clarifies. No decompilation was or will be done. | **UNCLEAR** |
| **Modification of the software** | §5(4) no modification; §5(5) don't remove/alter identification features; §5(3) DIAL may apply technical protection measures. | Patching binaries is out of scope. Injecting code into the process at start (startup hook) may or may not count as "modifying the software": no files change, but foreign code runs inside the program. | **UNCLEAR** (in-process hooks) |
| **API access** | No API is offered or promised; §4(3): customer has no claim to a specific scope/configuration/functionality. §5(6): DIAL may change the software any time and owes no development. | No licence grant for, nor prohibition of, programmatic access. No stability guarantee of any interface. | **UNCLEAR** (silent) |
| **Automation** | Nothing found about scripting, bots, unattended or batch use. §5(1): non-exclusive, non-transferable, non-sublicensable right to use "for its own business purposes only", on a specific hardware; limited to ordered utilisation units. | Driving the GUI the user is entitled to use, on the licensed machine, is not mentioned either way. Running on multiple machines/VMs/CI is restricted by the single-hardware clause. | **UNCLEAR** (silent) / **RESTRICTED** (multi-machine) |
| **Redistribution of proprietary components** | §5(1) non-transferable/non-sublicensable. No right to redistribute DIAL binaries is granted. | Never vendor or ship DIAL DLLs/photometric catalogs. Build against the user's own installation only. | **RESTRICTED** |
| **Third-party integration** | §7 describes the official "DIALux Bridge for Autodesk Revit" as a *pro feature* needing an active DIALux Pro subscription and a Revit licence. §6: OSS components follow their own licences. | Confirms DIAL ships an official, paid integration path with Revit; says nothing about third-party integrators. | **UNCLEAR** |
| **Commercial use / audience** | §1, §5(1): for companies / independent professionals only (B2B) | An evaluation/hobby user may not be covered; clarify who the end users of DIALux AI Studio would be. | **RESTRICTED** (audience) |
| **Licence-state integrity** | §5(3), §10(6): technical protection; entitlement lapses if unpaid; pro features need login | Never bypass login/entitlement checks (also a project rule). | **RESTRICTED** |
| **Liability / warranty** | §11–12: liability only for intent, gross negligence or breach of essential obligations; no no-fault liability | Data loss from experiments is largely at the customer's risk → backups mandatory. | informational |
| **Terms may change** | §2: DIAL may change terms; deemed accepted on continued use | Re-check the terms per release; store the hash of the licence file in compatibility records. | informational |
| **Manufacturer data / luminaires** | Not in these terms; the app mentions manufacturer-membership and Pro "unlock non-members" **[CLAIM, from a third-party README]** | Manufacturer photometry/catalog content has its own terms. | **UNCLEAR** |

## 3. Third-party projects' own statements about legality (CLAIM)
- `FaintGhost/go-dialux-mcp` and its fork `Wassim_Dialux_MCP` say the integration "depends on private, build-specific interfaces and is not a vendor-supported automation API" and does not distribute DIAL binaries. The upstream README also mentions analysis with a reverse-engineering tool (REA) and says "decompiled vendor source" must be kept out of public commits, and refers to a "confidential STF specification". These statements indicate that the discovery of those interfaces likely involved decompilation, which §5(4) prohibits. **We cannot rely on, copy or extend their findings without legal clarification.**
- No repository gives a legal opinion or a written DIAL permission.

## 4. Permitted / restricted / unclear summary
| Category | Items |
|---|---|
| **Permitted (by reasonable reading, to confirm)** | Using DIALux normally on the licensed machine for the licensee's own business; file-based exchange using DIALux's own import/export commands; reading install metadata (version, file list, manifests, UI string resources); using DIALux's UI the user is entitled to. |
| **Restricted** | Decompiling / reverse engineering; modifying or patching binaries; removing identifiers; bypassing entitlement/protection; redistributing DIAL components; use on more than one hardware; non-business (consumer) use. |
| **Unclear** | Programmatic/GUI automation (silent); metadata-level inspection of assemblies; in-process hooks / startup hooks / reflection on internal types; unattended/batch use; offering a product to third parties that automates DIALux; use of manufacturer data in automated flows. |

## 5. Consequences for this project
1. Decisions already made in `SECURITY_AND_SAFETY.md` stand: no binary modification, no entitlement bypass, no redistribution.
2. **Gate G-LEGAL:** no in-process hook, reflection-based call, or decompilation-derived knowledge enters this repo until DIAL gives written clarification (see ADR-0002/0003).
3. **Metadata inspection freeze:** Phase 0 string scanning was limited to five interface assemblies and produced type names only. No further assembly-level inspection is done in Phase 1 beyond manifests (`*.deps.json`, `runtimeconfig.json`) and UI resource strings, pending clarification.
4. Prefer vendor-provided mechanisms (import/export menus, file association) — these are plainly within normal use.

## 6. Recommended questions to DIAL (support / licensing contact)
1. May a licensed user control DIALux evo through UI Automation / scripted GUI interaction for their own projects?
2. Does DIAL offer or plan a supported automation API, SDK or CLI? Is the STF specification obtainable under NDA (a third party mentions it as confidential)?
3. Is loading a user-written .NET startup hook into the user's own DIALux process for read/write project access acceptable under §5(4)?
4. Is inspecting the metadata of installed assemblies for interoperability purposes acceptable?
5. May a product that automates DIALux be distributed to other licensees (without bundling DIAL files)?
6. Are multi-session/VM/CI executions permitted for a licensed seat?

Record answers (with date/source) in `docs/reports/` and update this file.

## 7. Evidence trail
- `License_EN_v1.html` read in full on 2026-12-13 (sections 1–13). Extracted plain text kept outside the repository.
- Authenticode: `DIALux_x64.exe` and sampled DLLs are signed by *DIAL GmbH* (status Valid) [OBS] → modifying them would invalidate signatures and violates §5(4) anyway.
