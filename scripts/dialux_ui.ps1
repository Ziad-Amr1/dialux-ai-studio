<#
.SYNOPSIS
  Allow-listed UI Automation driver for a running DIALux evo. Emits a single JSON object.

.DESCRIPTION
  Must be run inside the user's interactive desktop session (a service/agent desktop cannot
  see the window). Actions:
    status      read-only: process + main window + top-level tabs
    version     read-only: executable file version and exact build match
    modes       read-only: list InteractionMode tabs
    dump        read-only: bounded UIA tree (Name/ControlType/AutomationId/ClassName/patterns)
    select-mode view-only: switch to an allow-listed InteractionMode tab
    open-copy   copy a .evo and open the COPY (never the original) via the OS association
  It never edits/saves/imports/exports/calculates and never touches the original project.

.EXAMPLE
  powershell -NoProfile -File scripts\dialux_ui.ps1 -Action status
.EXAMPLE
  powershell -NoProfile -File scripts\dialux_ui.ps1 -Action select-mode -Mode OutputMode
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('status','version','modes','dump','select-mode','open-copy')][string]$Action,
  [ValidateSet('ProjectInfoMode','BuildingConstructionMode','LightingDesignMode','ResultMode','ExportMode','OutputMode')][string]$Mode,
  [string]$Evo,
  [string]$ProcessName = 'DIALux_x64',
  [string]$WorkDir = (Join-Path $env:TEMP 'dialux-ai-open'),
  [switch]$AllowOriginal,
  [int]$MaxDepth = 6,
  [int]$MaxNodes = 1500,
  [int]$WaitSeconds = 60
)

$ErrorActionPreference = 'Stop'
$result = [ordered]@{ action = $Action; ok = $false; timestamp = (Get-Date).ToString('o'); dialux_running = $false }

function Get-MainWindow([int]$pidValue) {
  try {
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $pidValue)
    return [System.Windows.Automation.AutomationElement]::RootElement.FindFirst([System.Windows.Automation.TreeScope]::Children, $cond)
  } catch { return $null }
}

function Get-TopTabs($win) {
  $tabs = @()
  if ($null -eq $win) { return $tabs }
  $els = $win.FindAll([System.Windows.Automation.TreeScope]::Descendants,
    (New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty,
      [System.Windows.Automation.ControlType]::TabItem)))
  foreach ($t in $els) { $tabs += @{ name = $t.Current.Name; automation_id = $t.Current.AutomationId } }
  return $tabs
}

function Invoke-Dump($procs, $maxDepth, $maxNodes) {
  $lines = New-Object System.Collections.Generic.List[string]
  $script:count = 0
  $walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker
  function Walk($el, $depth) {
    if ($script:count -ge $maxNodes -or $depth -gt $maxDepth) { return }
    $script:count++
    $c = $el.Current
    $pat = ($el.GetSupportedPatterns() | ForEach-Object { $_.ProgrammaticName -replace 'Identifiers\.Pattern','' }) -join '|'
    $lines.Add(('{0}{1} | name="{2}" | id="{3}" | class="{4}" | enabled={5} | patterns={6}' -f ('  ' * $depth), $c.ControlType.ProgrammaticName.Replace('ControlType.',''), $c.Name, $c.AutomationId, $c.ClassName, $c.IsEnabled, $pat))
    $child = $walker.GetFirstChild($el)
    while ($null -ne $child) { Walk $child ($depth + 1); $child = $walker.GetNextSibling($child) }
  }
  foreach ($p in $procs) {
    $win = Get-MainWindow $p.Id
    if ($null -ne $win) { Walk $win 0 }
  }
  return $lines.ToArray()
}

try {
  if ($Action -eq 'open-copy') {
    if (-not $Evo) { throw 'open-copy requires -Evo <path>' }
    $src = (Resolve-Path -LiteralPath $Evo).Path
    if ($src -match '[\\/]DIALux[\\/]Projects[\\/]' -and -not $AllowOriginal) {
      throw 'refusing: source looks like a live DIALux project; pass a working copy or -AllowOriginal'
    }
    New-Item -ItemType Directory -Force -Path $WorkDir | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    $target = Join-Path $WorkDir ((Split-Path $src -LeafBase) + "_copy_$stamp.evo")
    Copy-Item -LiteralPath $src -Destination $target -Force
    $before = (Get-FileHash -LiteralPath $src -Algorithm SHA256).Hash
    $after = (Get-FileHash -LiteralPath $target -Algorithm SHA256).Hash
    $proc = Start-Process -FilePath $target -PassThru
    $result.dialux_running = $true
    $result.copy = @{ source = $src; target = $target; pid = $proc.Id; sha256_match = ($before -eq $after) }
    $result.ok = $true
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 0
  }

  $procs = @(Get-Process -Name $ProcessName -ErrorAction SilentlyContinue)
  $result.processes = @($procs | ForEach-Object {
    @{ name = $_.Name; pid = $_.Id; responding = $_.Responding; title = $_.MainWindowTitle; handle = [int64]$_.MainWindowHandle }
  })
  $result.dialux_running = ($procs.Count -gt 0)
  if ($procs.Count -eq 0) {
    $result.error = "NOT_RUNNING: process '$ProcessName' not found"
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 2
  }

  if ($Action -eq 'dump') {
    $result.dump = Invoke-Dump $procs $MaxDepth $MaxNodes
    $result.ok = $true
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 0
  }

  $first = $procs[0]
  if ($Action -eq 'version') {
    $exePath = $first.Path
    if (-not $exePath) {
      try { $exePath = $first.MainModule.FileName } catch { $exePath = $null }
    }
    if (-not $exePath -or -not (Test-Path -LiteralPath $exePath -PathType Leaf)) {
      throw 'VERSION_UNAVAILABLE: could not resolve the running DIALux executable path'
    }
    $fileInfo = (Get-Item -LiteralPath $exePath).VersionInfo
    $fileVersion = [string]$fileInfo.FileVersion
    $expectedVersion = '5.14.1.2'
    $result.executable = $exePath
    $result.file_version = $fileVersion
    $result.product_version = [string]$fileInfo.ProductVersion
    $result.expected_version = $expectedVersion
    $result.exact_build_match = ($fileVersion.Trim() -eq $expectedVersion)
    $result.ui_map_verified = $false
    $result.native_write_enabled = $false
    $result.note = 'A matching file version is only a preflight; native write/calculation actions remain disabled until version-specific UI controls are verified.'
    $result.ok = $true
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 0
  }
  $win = Get-MainWindow $first.Id
  $result.window = @{
    found = ($null -ne $win)
    pid = $first.Id
    title = if ($null -ne $win) { $win.Current.Name } else { $first.MainWindowTitle }
    automation_id = if ($null -ne $win) { $win.Current.AutomationId } else { '' }
    class_name = if ($null -ne $win) { $win.Current.ClassName } else { '' }
  }

  if ($Action -eq 'status') {
    $result.tabs = Get-TopTabs $win
    $result.ok = $true
  }
  elseif ($Action -eq 'modes') {
    $result.modes = Get-TopTabs $win
    $result.ok = $true
  }
  elseif ($Action -eq 'select-mode') {
    if (-not $Mode) { throw 'select-mode requires -Mode' }
    $tabs = Get-TopTabs $win
    $match = $tabs | Where-Object { $_.name -like "*InteractionModes*$Mode" } | Select-Object -First 1
    if ($null -eq $match) { throw "MODE_NOT_FOUND: $Mode" }
    $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::NameProperty, $match.name)
    $el = $win.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
    $el.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
    $result.mode_selected = $match.name
    $result.ok = $true
  }

  $result | ConvertTo-Json -Depth 6 -Compress
  exit 0
}
catch {
  $result.error = $_.Exception.Message
  $result | ConvertTo-Json -Depth 6 -Compress
  exit 1
}
