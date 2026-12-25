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
  Luminaire import is a separate opt-in catalog action. It never edits/saves the source
  project; opening a project always requires a disposable working copy.

.EXAMPLE
  powershell -NoProfile -File scripts\dialux_ui.ps1 -Action status
.EXAMPLE
  powershell -NoProfile -File scripts\dialux_ui.ps1 -Action select-mode -Mode OutputMode
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('status','version','modes','dump','select-mode','open-copy','import-luminaire')][string]$Action,
  [ValidateSet('ProjectInfoMode','BuildingConstructionMode','LightingDesignMode','ResultMode','ExportMode','OutputMode')][string]$Mode,
  [string]$Evo,
  [string]$FilePath,
  [int]$ProcessId = 0,
  [string]$ProcessName = 'DIALux_x64',
  [string]$WorkDir = $(if ($env:DIALUX_AI_WORKSPACE) {
    Join-Path $env:DIALUX_AI_WORKSPACE 'working-copies'
  } else {
    Join-Path $env:TEMP 'dialux-ai-open'
  }),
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


function Get-ProcessWindows([int]$pidValue) {
  $cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $pidValue)
  return [System.Windows.Automation.AutomationElement]::RootElement.FindAll(
    [System.Windows.Automation.TreeScope]::Children, $cond)
}
function Find-ElementById($windows, [string]$automationId) {
  $cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::AutomationIdProperty, $automationId)
  foreach ($window in $windows) {
    if ($null -eq $window) { continue }
    $element = $window.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
    if ($null -ne $element) { return $element }
  }
  return $null
}
function Find-MenuItemByName($windows, [string]$name) {
  $typeCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
    [System.Windows.Automation.ControlType]::MenuItem)
  $nameCond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::NameProperty, $name)
  $cond = New-Object System.Windows.Automation.AndCondition($typeCond, $nameCond)
  foreach ($window in $windows) {
    if ($null -eq $window) { continue }
    $element = $window.FindFirst([System.Windows.Automation.TreeScope]::Descendants, $cond)
    if ($null -ne $element) { return $element }
  }
  return $null
}
function Expand-MenuItem($element) {
  try {
    $element.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand()
  } catch { throw "MENU_EXPAND_FAILED: $($_.Exception.Message)" }
}
function Invoke-UIAElement($element) {
  try {
    $element.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
  } catch { throw "UIA_INVOKE_FAILED: $($_.Exception.Message)" }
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
    if (-not $env:DIALUX_AI_WORKSPACE) {
      throw 'WORKSPACE_NOT_CONFIGURED: set DIALUX_AI_WORKSPACE before opening a working copy'
    }
    $workspaceRoot = [System.IO.Path]::GetFullPath($env:DIALUX_AI_WORKSPACE)
    $workPath = [System.IO.Path]::GetFullPath($WorkDir)
    $workspacePrefix = $workspaceRoot
    if (-not $workspacePrefix.EndsWith([string][System.IO.Path]::DirectorySeparatorChar)) {
      $workspacePrefix += [System.IO.Path]::DirectorySeparatorChar
    }
    if (-not $workPath.Equals($workspaceRoot, [System.StringComparison]::OrdinalIgnoreCase) -and
        -not $workPath.StartsWith($workspacePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
      throw "WORKSPACE_PATH_DENIED: working-copy destination must stay inside $workspaceRoot"
    }
    New-Item -ItemType Directory -Force -Path $workPath | Out-Null
    $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
    $target = Join-Path $workPath ((Split-Path $src -LeafBase) + "_copy_$stamp.evo")
    if (Test-Path -LiteralPath $target) { throw "WORKING_COPY_ALREADY_EXISTS: $target" }
    Copy-Item -LiteralPath $src -Destination $target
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
  if ($ProcessId -gt 0) { $procs = @($procs | Where-Object { $_.Id -eq $ProcessId }) }
  $result.processes = @($procs | ForEach-Object {
    @{ name = $_.Name; pid = $_.Id; responding = $_.Responding; title = $_.MainWindowTitle; handle = [int64]$_.MainWindowHandle }
  })
  $result.dialux_running = ($procs.Count -gt 0)
  if ($procs.Count -eq 0) {
    $result.error = "NOT_RUNNING: process '$ProcessName' not found"
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 2
  }
  if ($Action -eq 'import-luminaire' -and $ProcessId -eq 0 -and $procs.Count -gt 1) {
    throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
  }

  if ($Action -eq 'dump') {
    $result.dump = Invoke-Dump $procs $MaxDepth $MaxNodes
    $result.ok = $true
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 0
  }


  if ($Action -eq 'import-luminaire') {
    if (-not $FilePath) { throw 'import-luminaire requires -FilePath' }
    $resolvedFile = (Resolve-Path -LiteralPath $FilePath -ErrorAction Stop).Path
    $extension = [System.IO.Path]::GetExtension($resolvedFile).ToLowerInvariant()
    if ($extension -notin @('.ies', '.ldt', '.gldf', '.uld', '.cib', '.ltl')) {
      throw "UNSUPPORTED_LUMINAIRE_FILE: $extension"
    }
    $targetProcess = $procs[0]
    $result.ui_language = 'assumed-en'
    $windows = @(Get-ProcessWindows $targetProcess.Id)
    $fileMenu = Find-MenuItemByName $windows 'File'
    if ($null -eq $fileMenu) { throw 'FILE_MENU_NOT_FOUND' }
    Expand-MenuItem $fileMenu
    Start-Sleep -Milliseconds 250
    $windows = @(Get-ProcessWindows $targetProcess.Id)
    $importMenu = Find-MenuItemByName $windows 'Import'
    if ($null -eq $importMenu) { throw 'IMPORT_MENU_NOT_FOUND' }
    Expand-MenuItem $importMenu
    Start-Sleep -Milliseconds 250
    $windows = @(Get-ProcessWindows $targetProcess.Id)
    $luminaireCommand = Find-ElementById $windows 'ImportLuminaire'
    if ($null -eq $luminaireCommand) { throw 'IMPORT_LUMINAIRE_COMMAND_NOT_FOUND' }
    Invoke-UIAElement $luminaireCommand

    $dialogWindow = $null
    $fileNameEdit = $null
    for ($attempt = 0; $attempt -lt 60; $attempt++) {
      $windows = @(Get-ProcessWindows $targetProcess.Id)
      foreach ($window in $windows) {
        $candidate = Find-ElementById @($window) '1148'
        if ($null -ne $candidate -and
            $candidate.Current.ControlType -eq [System.Windows.Automation.ControlType]::Edit) {
          $dialogWindow = $window
          $fileNameEdit = $candidate
          break
        }
      }
      if ($null -ne $fileNameEdit) { break }
      Start-Sleep -Milliseconds 250
    }
    if ($null -eq $fileNameEdit) { throw 'OPEN_DIALOG_FILENAME_FIELD_NOT_FOUND' }
    try {
      $fileNameEdit.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).SetValue($resolvedFile)
    } catch { throw "OPEN_DIALOG_SET_FILENAME_FAILED: $($_.Exception.Message)" }

    $buttonCondition = New-Object System.Windows.Automation.PropertyCondition(
      [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
      [System.Windows.Automation.ControlType]::Button)
    $buttons = $dialogWindow.FindAll(
      [System.Windows.Automation.TreeScope]::Descendants, $buttonCondition)
    $openButton = $null
    foreach ($button in $buttons) {
      if ($button.Current.IsEnabled -and
          $button.Current.Name -match '^(Open|فتح|Öffnen|Abrir|Ouvrir)$') {
        $openButton = $button
        break
      }
    }
    if ($null -eq $openButton) { throw 'OPEN_DIALOG_BUTTON_NOT_FOUND' }
    Invoke-UIAElement $openButton

    $dialogClosed = $false
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
      $windows = @(Get-ProcessWindows $targetProcess.Id)
      $stillOpen = $false
      foreach ($window in $windows) {
        if ($null -ne (Find-ElementById @($window) '1148')) { $stillOpen = $true; break }
      }
      if (-not $stillOpen) { $dialogClosed = $true; break }
      Start-Sleep -Milliseconds 250
    }
    if (-not $dialogClosed) { throw 'OPEN_DIALOG_DID_NOT_CLOSE' }
    $result.import = @{
      file_name = [System.IO.Path]::GetFileName($resolvedFile)
      process_id = $targetProcess.Id
      dialog_closed = $true
      verification = 'file_dialog_closed_only'
      note = 'Verify the luminaire appears in the DIALux catalog; no fixture was placed and no calculation was run.'
    }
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
) {
          $openButton = $button
          break
        }
      }
    }
    if ($null -eq $openButton) { throw 'OPEN_DIALOG_BUTTON_NOT_FOUND' }
    Invoke-UIAElement $openButton

    $dialogClosed = $false
    for ($attempt = 0; $attempt -lt 40; $attempt++) {
      $windows = @(Get-ProcessWindows $targetProcess.Id)
      $stillOpen = $false
      foreach ($window in $windows) {
        if ($null -ne (Find-ElementById @($window) '1148')) { $stillOpen = $true; break }
      }
      if (-not $stillOpen) { $dialogClosed = $true; break }
      Start-Sleep -Milliseconds 250
    }
    if (-not $dialogClosed) { throw 'OPEN_DIALOG_DID_NOT_CLOSE' }
    $result.import = @{
      file_name = [System.IO.Path]::GetFileName($resolvedFile)
      process_id = $targetProcess.Id
      dialog_closed = $true
      verification = 'file_dialog_closed_only'
      note = 'Verify the luminaire appears in the DIALux catalog; no fixture was placed and no calculation was run.'
    }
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
