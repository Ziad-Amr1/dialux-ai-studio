# Security and Safety

## Implemented controls (source-reviewed)

1. **No generic command execution tool.** The MCP server registers named tools; it does not expose shell, eval, or arbitrary script execution.
2. **Allow-listed UI actions.** The UI bridge accepts a fixed action set and passes arguments as a process argument vector, not an interpolated shell command.
3. **Explicit confirmation flags.** DIALux launch, working-copy open, mode selection, and luminaire import handlers require user_confirmed=true. This is a boolean confirmation input, **not** an operation-hash-bound approval token.
4. **Working-copy guard.** The UI bridge copies an EVO file before opening it and refuses a source path under a DIALux Projects path unless allow_original=True is explicitly supplied. The CLI exposes this override as ui --allow-original; avoid it.
5. **Local-only MCP transport.** The server uses stdio. No network listener is configured.
6. **Photometry provenance.** Catalog tools read user-supplied local files and do not download or redistribute manufacturer data.
7. **No native DIALux write backend.** Project/room/geometry/luminaire/calculation write tools are planned placeholders and return CAPABILITY_UNSUPPORTED.

## Controls that are NOT implemented

The following are design goals, not current guarantees:

- No operation-hash-bound, single-use approval_token implementation exists.
- No general dry-run diff + approval workflow is enforced across every file-writing handler.
- No general workspace path-confinement layer is applied to all file arguments or output paths.
- facade_build_rgb_gldf and dialux_prepare_import_handoff write user-selected output files. The MCP server withholds tools whose kind is write, but the local CLI dispatcher can currently invoke registered handlers. Treat these commands as local file writes and use disposable output paths.
- The user_confirmed boolean is not cryptographic, is not single-use, and is not bound to a reviewed operation payload.
- No general backup/restore or rollback system exists for generated files.
- No persistent, tamper-evident audit log is implemented.
- The --allow-original UI override can bypass the live-project path refusal. Do not use it on a source project.

## Operational rules

- Use a disposable working copy of an EVO project. Never pass the original project path to a write-capable or UI action.
- Do not use --allow-original for normal workflows.
- Put generated GLDF packages and handoff manifests in a dedicated scratch/output directory, not beside source project files.
- Review file paths and photometry sources before invoking tools.
- A closed import dialog is not evidence that DIALux accepted a luminaire.
- No DIALux project should be opened, edited, imported, saved, or calculated as part of CI.
- Do not use undocumented APIs, reflection, injection, licence bypasses, or desktop/session isolation workarounds.

## Data and privacy

- Never commit credentials, personal project files, DIALux binaries, or manufacturer photometry.
- Project titles, file paths, and UI element names may be sensitive. Review experiment logs before sharing or committing them.
- Keep generated project artifacts under ignored artifacts/ paths.

## Experimental code policy

Reverse-engineering or version-specific probes belong in research/experimental/ and must remain isolated from runtime packages. Every experiment must state its prerequisites, whether it is read-only, its expected evidence, and its actual result. Do not promote a capability from UNVERIFIED based on static code alone.
