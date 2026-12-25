<#
.SYNOPSIS
  Owner-run E-003 probe: launch DIALux with a disposable EVO working copy.
.DESCRIPTION
  Does not click UI controls or save the project. Captures process/window observations and
  hashes the supplied working copy before and after launch. Run in the user's interactive
  Windows session. Never pass an original project under DIALux\Projects.
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][string]$ExecutablePath,
  [Parameter(Mandatory)][string]$WorkingCopy,
  [ValidateRange(5, 120)][int]$WaitSeconds = 20,
  [string]$OutFile
)
$ErrorActionPreference = 'Stop'

$exe = (Resolve-Path -LiteralPath $ExecutablePath).Path
$project = (Resolve-Path -LiteralPath $WorkingCopy).Path
if ([IO.Path]::GetExtension($exe).ToLowerInvariant() -ne '.exe') {
  throw 'ExecutablePath must point to a Windows .exe file.'
}
if ([IO.Path]::GetExtension($project).ToLowerInvariant() -ne '.evo') {
  throw 'WorkingCopy must point to a .evo file.'
}
if ($project.ToLowerInvariant().Replace('/', '\') -match '\dialux\projects\') {
  throw 'Refusing a project inside DIALux\Projects. Supply a disposable copy elsewhere.'
}

$beforeHash = (Get-FileHash -LiteralPath $project -Algorithm SHA256).Hash
$version = (Get-Item -LiteralPath $exe).VersionInfo.FileVersion
$before = @(Get-Process -Name 'DIALux_x64' -ErrorAction SilentlyContinue | ForEach-Object {
  [ordered]@{ pid = $_.Id; title = $_.MainWindowTitle; responding = $_.Responding }
})
$startedAt = Get-Date
$launchPid = $null
$launchError = $null
try {
  $quotedProject = '"' + $project + '"'
  $launched = Start-Process -FilePath $exe -ArgumentList $quotedProject -PassThru
  $launchPid = $launched.Id
} catch {
  $launchError = $_.Exception.Message
}
Start-Sleep -Seconds $WaitSeconds
$after = @(Get-Process -Name 'DIALux_x64' -ErrorAction SilentlyContinue | ForEach-Object {
  [ordered]@{ pid = $_.Id; title = $_.MainWindowTitle; responding = $_.Responding }
})
$afterHash = (Get-FileHash -LiteralPath $project -Algorithm SHA256).Hash
$result = [ordered]@{
  experiment = 'E-003'
  status = if ($launchError) { 'launch_failed' } elseif ($after.Count -gt 0) { 'process_observed_only' } else { 'no_process_observed' }
  executable = $exe
  executable_version = $version
  working_copy = $project
  working_copy_sha256_before = $beforeHash
  working_copy_sha256_after = $afterHash
  working_copy_unchanged = ($beforeHash -eq $afterHash)
  process_id_returned_by_start_process = $launchPid
  processes_before = $before
  processes_after = $after
  wait_seconds = $WaitSeconds
  elapsed_seconds = [math]::Round(((Get-Date) - $startedAt).TotalSeconds, 2)
  launch_error = $launchError
  verification = 'process_and_hash_observation_only'
  manual_checks_required = @(
    'Did DIALux display the supplied disposable project?',
    'Were any first-run, licence, or open dialogs displayed?',
    'Was an existing DIALux process reused?',
    'Was an unsaved/dirty indicator visible?'
  )
  note = 'A started process or visible window does not prove the intended project opened. Do not save the project during this experiment.'
}
$json = $result | ConvertTo-Json -Depth 6
if ($OutFile) {
  $parent = Split-Path -Parent $OutFile
  if ($parent) { New-Item -ItemType Directory -Force -Path $parent | Out-Null }
  Set-Content -LiteralPath $OutFile -Value $json -Encoding utf8
}
$json
