# Repository integrity checks (no DIALux required). Exit code 1 on failure.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$fail = 0
function Check($ok, $msg) { if ($ok) { "PASS  $msg" } else { "FAIL  $msg"; $script:fail++ } }

$required = @(
 'README.md','CONTRIBUTING.md','LICENSE','CHANGELOG.md','.gitignore','.gitattributes','.editorconfig','pyproject.toml',
 'docs/README.md','docs/PROJECT_VISION.md','docs/TECHNICAL_FEASIBILITY_AUDIT.md','docs/SYSTEM_ARCHITECTURE.md',
 'docs/IMPLEMENTATION_ROADMAP.md','docs/MCP_TOOL_SPECIFICATION.md','docs/DIALUX_INTEGRATION_RESEARCH.md',
 'docs/SECURITY_AND_SAFETY.md','docs/TESTING_STRATEGY.md','docs/VERSION_COMPATIBILITY.md','docs/DECISIONS/README.md',
 '.github/workflows/ci.yml','scripts/inspect_dialux_install.ps1')
foreach ($f in $required) { Check (Test-Path (Join-Path $root $f)) "exists: $f" }
foreach ($d in 'src/mcp-server','src/dialux-bridge','src/project-engine','src/geometry-engine','src/lighting-engine','src/qa-engine','src/reporting','tests/unit','tests/integration','tests/compatibility','tests/fixtures','docs/reports','research/experimental') {
  Check (Test-Path (Join-Path $root $d)) "dir: $d" }

# Markdown relative links resolve
Get-ChildItem $root -Recurse -Filter *.md -File | Where-Object FullName -notmatch '\\\.git\\' | ForEach-Object {
  $dir = $_.DirectoryName
  [regex]::Matches((Get-Content $_.FullName -Raw), '\]\((?!https?:|#|mailto:)([^)#\s]+)') | ForEach-Object {
    $t = $_.Groups[1].Value
    Check (Test-Path (Join-Path $dir $t)) "link: $($_.Value) in $($_.FullName.Substring($root.Length+1))" } } | Where-Object { $_ -like 'FAIL*' }

# No forbidden files tracked/staged candidates
$bad = Get-ChildItem $root -Recurse -File -Include *.evo,*.dlx,*.opk2,*.env,*.pfx -ErrorAction SilentlyContinue | Where-Object FullName -notmatch '\\\.git\\'
Check ($bad.Count -eq 0) 'no proprietary/secret file types present'

if ($fail) { "`n$fail check(s) failed"; exit 1 } else { "`nAll checks passed" }
