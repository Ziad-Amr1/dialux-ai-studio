<#
.SYNOPSIS
  READ-ONLY inventory of the local DIALux evo installation and .NET/Python toolchain.
.DESCRIPTION
  Reproduces the evidence in docs/reports/install_inventory_2026-12-12.md.
  Never launches DIALux, never loads DIALux assemblies (scans raw bytes only),
  never writes inside the installation. Output goes to stdout or -OutFile.
#>
[CmdletBinding()]
param([string]$OutFile)

$ErrorActionPreference = 'Continue'
$out = New-Object System.Collections.Generic.List[string]
function Say($s) { $out.Add([string]$s) }

Say "# DIALux install inventory ($(Get-Date -Format s))"

Say "`n## Registry"
Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall' -ErrorAction SilentlyContinue |
  ForEach-Object { Get-ItemProperty $_.PSPath } | Where-Object DisplayName -match 'dialux' |
  ForEach-Object { Say "$($_.DisplayName) | $($_.DisplayVersion) | $($_.InstallLocation)" }

$root = 'C:\Program Files\DIAL GmbH\DIALux'
if (-not (Test-Path $root)) { Say "DIALux not found at $root"; $out; return }

Say "`n## Executables"
Get-ChildItem $root -Filter *.exe | ForEach-Object { Say "$($_.Name) $($_.VersionInfo.FileVersion)" }

Say "`n## Target framework (from DIALux_x64.runtimeconfig.json)"
Get-Content "$root\DIALux_x64.runtimeconfig.json" -ErrorAction SilentlyContinue | ForEach-Object { Say $_ }

Say "`n## Assembly counts"
Say "dll files: $((Get-ChildItem $root -Recurse -Filter *.dll).Count)"
Say "Dialux.* dlls: $((Get-ChildItem $root -Filter 'Dialux.*.dll').Count)"

Say "`n## Integration-relevant assemblies"
Get-ChildItem $root -Filter 'Dialux.*.dll' | Where-Object Name -match 'Import|Export|Plugin|Persistence|ResultsHandling|ProjectData\.Interfaces|FileHandling|ProjectHandling|Communication' |
  ForEach-Object { Say $_.Name }

Say "`n## Raw-byte interface-name scan (no assembly loading)"
foreach ($n in 'Dialux.PluginTypes.Interfaces','Dialux.Plugin.Module.Interfaces','Dialux.Export.Interfaces','Dialux.InteractionResultsHandling.Interfaces','Dialux.InteractionProjectHandling.Interfaces') {
  $p = "$root\$n.dll"; if (-not (Test-Path $p)) { continue }
  $t = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($p)) -replace '[^\x20-\x7e]',' '
  $names = [regex]::Matches($t,'\bI[A-Z][A-Za-z]{6,45}\b') | ForEach-Object Value | Sort-Object -Unique | Select-Object -First 40
  Say "$n : $($names -join ', ')"
}

Say "`n## Sibling DIAL components"
Get-ChildItem 'C:\Program Files (x86)\DIAL GmbH' -Depth 1 -Filter *.exe -ErrorAction SilentlyContinue | ForEach-Object { Say $_.FullName }

Say "`n## Toolchain"
Say "git: $(git --version 2>&1)"
Say "python: $(python --version 2>&1)"
dotnet --list-sdks 2>&1 | ForEach-Object { Say "dotnet sdk: $_" }
dotnet --list-runtimes 2>&1 | ForEach-Object { Say "dotnet runtime: $_" }

Say "`n## Running DIALux processes"
Get-Process | Where-Object Name -match 'dialux' | ForEach-Object { Say "$($_.Name) pid=$($_.Id)" }

if ($OutFile) { $out | Set-Content -Encoding utf8 $OutFile } else { $out }
