# Repository integrity checks (no DIALux required). Exit code 1 on failure.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$fail = 0
function Check($ok, $msg) { if ($ok) { "PASS  $msg" } else { "FAIL  $msg"; $script:fail++ } }

$required = @(
 'README.md','CONTRIBUTING.md','LICENSE','CHANGELOG.md','.gitignore','.gitattributes','.editorconfig','pyproject.toml',
 'docs/README.md','docs/PROJECT_VISION.md','docs/TECHNICAL_FEASIBILITY_AUDIT.md','docs/SYSTEM_ARCHITECTURE.md',
 'docs/IMPLEMENTATION_ROADMAP.md','docs/MCP_TOOL_SPECIFICATION.md','docs/DIALUX_INTEGRATION_RESEARCH.md',
 'docs/SECURITY_AND_SAFETY.md','docs/TESTING_STRATEGY.md','docs/OWNER_RUN_EXPERIMENTS_E002_E003.md','docs/VERSION_COMPATIBILITY.md','docs/DECISIONS/README.md',
 '.github/workflows/ci.yml','scripts/inspect_dialux_install.ps1','scripts/uia_dump.ps1','scripts/run_owner_e003.ps1','docs/DECISIONS/0003-legal-gate-and-reuse-policy.md','docs/reports/LICENSING_INVESTIGATION.md','docs/reports/OPEN_SOURCE_MCP_REVIEW.md','docs/reports/UI_AUTOMATION_FEASIBILITY.md','docs/reports/PROJECT_INTERCHANGE_INVESTIGATION.md','docs/reports/DOTNET_INTEGRATION_INVESTIGATION.md','docs/reports/INTEGRATION_STRATEGY_COMPARISON.md','docs/reports/LOCAL_MCP_ECOSYSTEM_REVIEW.md','docs/reports/PHASE1_EXECUTIVE_SUMMARY.md')
foreach ($f in $required) { Check (Test-Path (Join-Path $root $f)) "exists: $f" }
foreach ($d in 'src/mcp-server','src/dialux-bridge','src/project-engine','src/geometry-engine','src/lighting-engine','src/qa-engine','src/reporting','tests/unit','tests/integration','tests/compatibility','tests/fixtures','docs/reports','research/experimental') {
  Check (Test-Path (Join-Path $root $d)) "dir: $d" }

# Markdown relative links resolve
foreach ($md in Get-ChildItem $root -Recurse -Filter *.md -File | Where-Object FullName -notmatch '\\\.git\\') {
  $text = [IO.File]::ReadAllText($md.FullName)
  foreach ($m in [regex]::Matches($text, '\]\((?!https?:|#|mailto:)([^)#\s]+)')) {
    Check (Test-Path (Join-Path $md.DirectoryName $m.Groups[1].Value)) "link $($m.Groups[1].Value) in $($md.Name)"
  }
}
# No forbidden files tracked/staged candidates
$bad = Get-ChildItem $root -Recurse -File -Include *.evo,*.dlx,*.opk2,*.env,*.pfx -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notmatch '\\(\.git|artifacts)\\' }
Check ($bad.Count -eq 0) 'no proprietary/secret file types present'

if ($fail) { "`n$fail check(s) failed"; exit 1 } else { "`nAll checks passed" }

