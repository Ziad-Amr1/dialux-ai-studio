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
    select-tool  select one captured, allow-listed tool tab (session UI only)
    invoke-tool-action arm one captured UI command on a verified workspace copy (opt-in)
    inspect-project-tree read visible Project Tree entries (read-only; tool must be selected)
    inspect-import-menu expand File > Import and list available formats (no import is started)
    inspect-active-luminaire read active luminaire identity/photometry fields (read-only)
    calculate   press the calculation button and observe its enabled-state lifecycle (opt-in)
  Luminaire import is a separate opt-in catalog action. It never edits/saves the source
  project; opening a project always requires a disposable working copy.

.EXAMPLE
  powershell -NoProfile -File scripts\dialux_ui.ps1 -Action status
.EXAMPLE
  powershell -NoProfile -File scripts\dialux_ui.ps1 -Action select-mode -Mode OutputMode
#>
[CmdletBinding()]
param(
  [Parameter(Mandatory)][ValidateSet('status','version','modes','dump','select-mode','select-tool','invoke-tool-action','inspect-project-tree','inspect-import-menu','inspect-active-luminaire','open-copy','import-luminaire','calculate')][string]$Action,
  [ValidateSet('ProjectInfoMode','BuildingConstructionMode','LightingDesignMode','ResultMode','ExportMode','OutputMode')][string]$Mode,
  [string]$Evo,
  [string]$FilePath,
  [ValidateSet('IfcTool','SpaceTool','RoomElementTool','MaterialTool','LuminaireArrangementTool','LampTool','LightSceneTool','DwgExportTool','IfcExportTool','DrawingTool','SiteTool','StoreyTool','BuildingOpeningTool','FacadeElementTool','RoofTool','CeilingTool','OpeningTool','FurnitureTool','JointTool','FilterTool','MaintenanceFactorTool','EnergyPerformanceTool','EmergencyLightingLuminaireArrangementTool','LinesAndTextTool','MultiSelectionTool','ViewTool','ProjectTreeTool','OutputTreeTool','OutputLayoutTool','RaytraceTool','WorkplaneTool','TaskAreaTool','ActivityAreaTool','RoomMainSurfacesTool','EmergencyLightingAreasTool','ObtrusiveLightTool')][string]$ToolId,
  [ValidateSet('aid_DrawRectangle','aid_DrawPolygon','aid_DrawCircle','aid_DrawLine','aid_DrawPoint','aid_AddRectangleContour','aid_AddCircleContour','aid_AddPolygonContour','aid_RenderProjectDocument')][string]$ToolActionId,
  [int]$ProcessId = 0,
  [string]$ProcessName = 'DIALux_x64',
  [string]$WorkDir,
  [int]$MaxDepth = 6,
  [int]$MaxNodes = 1500,
  [ValidateRange(1,600)][int]$WaitSeconds = 30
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

function Find-ElementsById($windows, [string]$automationId) {
  $cond = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::AutomationIdProperty, $automationId)
  $foundElements = New-Object System.Collections.Generic.List[object]
  foreach ($window in $windows) {
    if ($null -eq $window) { continue }
    $found = $window.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
    foreach ($element in $found) { $foundElements.Add($element) }
  }
  return $foundElements.ToArray()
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
    if (-not $WorkDir) {
      $WorkDir = Join-Path $env:DIALUX_AI_WORKSPACE 'working-copies'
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
    $target = Join-Path $workPath (([System.IO.Path]::GetFileNameWithoutExtension($src)) + "_copy_$stamp.evo")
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


  if ($Action -eq 'inspect-active-luminaire') {
    if ($procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $target = $procs[0]
    $windows = @(Get-ProcessWindows $target.Id)

    $tabCandidates = @(Find-ElementsById $windows 'LuminaireArrangementTool')
    $tabs = @($tabCandidates | Where-Object {
      $_.Current.ControlType -eq [System.Windows.Automation.ControlType]::TabItem
    })
    if ($tabs.Count -ne 1) {
      throw "LUMINAIRE_TOOL_TAB_NOT_UNIQUE: found $($tabs.Count) TabItem controls"
    }
    $toolTab = $tabs[0]
    if (-not $toolTab.Current.IsEnabled) { throw 'LUMINAIRE_TOOL_TAB_DISABLED' }
    $selection = $null
    if (-not $toolTab.TryGetCurrentPattern(
        [System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selection)) {
      throw 'LUMINAIRE_TOOL_SELECTION_PATTERN_UNAVAILABLE'
    }
    if (-not $selection.Current.IsSelected) {
      throw 'LUMINAIRE_TOOL_NOT_SELECTED: select LuminaireArrangementTool first'
    }

    $activePanels = @(Find-ElementsById @($toolTab) 'ToolPartLuminaireType')
    $technicalPanels = @(Find-ElementsById @($toolTab) 'ToolPartLuminaireTechnicalData')
    if ($activePanels.Count -ne 1 -or $technicalPanels.Count -ne 1) {
      throw "LUMINAIRE_PANELS_NOT_UNIQUE: active=$($activePanels.Count), technical=$($technicalPanels.Count)"
    }

    $activeExpanded = $null
    $activeExpand = $null
    if ($activePanels[0].TryGetCurrentPattern(
        [System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$activeExpand)) {
      $activeExpanded = (
        $activeExpand.Current.ExpandCollapseState -eq
        [System.Windows.Automation.ExpandCollapseState]::Expanded
      )
    }
    $technicalExpanded = $null
    $technicalExpand = $null
    if ($technicalPanels[0].TryGetCurrentPattern(
        [System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$technicalExpand)) {
      $technicalExpanded = (
        $technicalExpand.Current.ExpandCollapseState -eq
        [System.Windows.Automation.ExpandCollapseState]::Expanded
      )
    }

    $identityTexts = New-Object System.Collections.Generic.List[string]
    $identityElements = $activePanels[0].FindAll(
      [System.Windows.Automation.TreeScope]::Descendants,
      (New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.ControlType]::Text))
    )
    foreach ($identityElement in $identityElements) {
      $value = [string]$identityElement.Current.Name
      if (-not [string]::IsNullOrWhiteSpace($value)) {
        $identityTexts.Add($value.Trim())
      }
    }

    $fieldIds = @(
      'LuminaireIndex',
      'LuminaireLabel',
      'TotalLuminaireFlux_1',
      'Load_1',
      'LightEfficiency_1'
    )
    $fields = @{}
    foreach ($fieldId in $fieldIds) {
      $matches = @(Find-ElementsById @($technicalPanels[0]) $fieldId)
      if ($matches.Count -gt 1) {
        throw "LUMINAIRE_FIELD_NOT_UNIQUE: $fieldId matched $($matches.Count)"
      }
      if ($matches.Count -eq 0) {
        $matches = @(Find-ElementsById @($activePanels[0]) $fieldId)
      }
      if ($matches.Count -gt 1) {
        throw "LUMINAIRE_FIELD_NOT_UNIQUE: $fieldId matched $($matches.Count)"
      }
      if ($matches.Count -eq 0) {
        $fields[$fieldId] = $null
        continue
      }
      $field = $matches[0]
      $valuePattern = $null
      if ($field.TryGetCurrentPattern(
          [System.Windows.Automation.ValuePattern]::Pattern, [ref]$valuePattern)) {
        $fields[$fieldId] = [string]$valuePattern.Current.Value
      } else {
        $fields[$fieldId] = [string]$field.Current.Name
      }
    }

    $equipmentOptions = @(Find-ElementsById @($technicalPanels[0]) 'EquipmentsComboBox_1_0')
    $equipment = $null
    if ($equipmentOptions.Count -eq 1) {
      $selectionPattern = $null
      if ($equipmentOptions[0].TryGetCurrentPattern(
          [System.Windows.Automation.SelectionPattern]::Pattern, [ref]$selectionPattern)) {
        $selectedItems = $selectionPattern.Current.GetSelection()
        if ($selectedItems.Count -gt 0) {
          $equipment = [string]$selectedItems[0].Current.Name
        }
      }
    }

    $result.active_luminaire = @{
      process_id = $target.Id
      tool_id = 'LuminaireArrangementTool'
      identity_texts = $identityTexts.ToArray()
      fields = $fields
      selected_equipment = $equipment
      active_luminaire_panel_expanded = $activeExpanded
      photometric_data_panel_expanded = $technicalExpanded
      read_only = $true
      placement_instance_verified = $false
      note = 'These values describe the active luminaire panel/definition. They are not proof that a luminaire instance has been placed in the scene.'
    }
    $result.ok = $true
    $result | ConvertTo-Json -Depth 8 -Compress
    exit 0
  }

  if ($Action -eq 'inspect-import-menu') {
    if ($procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $target = $procs[0]
    $windows = @(Get-ProcessWindows $target.Id)

    $fileCandidates = @(Find-ElementsById $windows 'File')
    $fileMenus = @($fileCandidates | Where-Object {
      $_.Current.ControlType -eq [System.Windows.Automation.ControlType]::MenuItem
    })
    if ($fileMenus.Count -ne 1) {
      throw "FILE_MENU_NOT_UNIQUE: found $($fileMenus.Count) menu items"
    }
    $fileMenu = $fileMenus[0]
    if (-not $fileMenu.Current.IsEnabled) { throw 'FILE_MENU_DISABLED' }
    $fileExpand = $null
    if (-not $fileMenu.TryGetCurrentPattern(
        [System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$fileExpand)) {
      throw 'FILE_MENU_EXPAND_PATTERN_UNAVAILABLE'
    }
    if ($fileExpand.Current.ExpandCollapseState -eq
        [System.Windows.Automation.ExpandCollapseState]::Collapsed) {
      $fileExpand.Expand()
      Start-Sleep -Milliseconds 150
    }

    $importCandidates = @(Find-ElementsById @($fileMenu) 'Import')
    $importItems = @($importCandidates | Where-Object {
      $_.Current.ControlType -eq [System.Windows.Automation.ControlType]::MenuItem
    })
    if ($importItems.Count -ne 1) {
      throw "IMPORT_MENU_NOT_UNIQUE: found $($importItems.Count) menu items under File"
    }
    $importMenu = $importItems[0]
    if (-not $importMenu.Current.IsEnabled) { throw 'IMPORT_MENU_DISABLED' }
    $importExpand = $null
    if (-not $importMenu.TryGetCurrentPattern(
        [System.Windows.Automation.ExpandCollapsePattern]::Pattern, [ref]$importExpand)) {
      throw 'IMPORT_MENU_EXPAND_PATTERN_UNAVAILABLE'
    }
    if ($importExpand.Current.ExpandCollapseState -eq
        [System.Windows.Automation.ExpandCollapseState]::Collapsed) {
      $importExpand.Expand()
      Start-Sleep -Milliseconds 250
    }

    $menuItems = $importMenu.FindAll(
      [System.Windows.Automation.TreeScope]::Descendants,
      (New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.ControlType]::MenuItem))
    )
    $options = New-Object System.Collections.Generic.List[object]
    foreach ($item in $menuItems) {
      $options.Add(@{
        name = [string]$item.Current.Name
        automation_id = [string]$item.Current.AutomationId
        enabled = [bool]$item.Current.IsEnabled
        class_name = [string]$item.Current.ClassName
      })
    }
    $result.import_menu = @{
      process_id = $target.Id
      menu_path = 'File > Import'
      expanded = $true
      option_count = $options.Count
      options = $options.ToArray()
      import_started = $false
      project_modified = $false
      read_only = $true
      note = 'Only the menu was expanded and inspected. No import option was selected and no file was opened.'
    }
    $result.ok = $true
    $result | ConvertTo-Json -Depth 8 -Compress
    exit 0
  }

  if ($Action -eq 'inspect-project-tree') {
    if ($procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $target = $procs[0]
    $windows = @(Get-ProcessWindows $target.Id)
    $tabCandidates = @(Find-ElementsById $windows 'ProjectTreeTool')
    $tabs = @($tabCandidates | Where-Object {
      $_.Current.ControlType -eq [System.Windows.Automation.ControlType]::TabItem
    })
    if ($tabs.Count -ne 1) {
      throw "PROJECT_TREE_TAB_NOT_UNIQUE: found $($tabs.Count) TabItem controls"
    }
    $treeTab = $tabs[0]
    if (-not $treeTab.Current.IsEnabled) { throw 'PROJECT_TREE_TAB_DISABLED' }
    $selection = $null
    if (-not $treeTab.TryGetCurrentPattern(
        [System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selection)) {
      throw 'PROJECT_TREE_SELECTION_PATTERN_UNAVAILABLE'
    }
    if (-not $selection.Current.IsSelected) {
      throw 'PROJECT_TREE_TAB_NOT_SELECTED: select ProjectTreeTool first'
    }

    $treeLists = @(Find-ElementsById @($treeTab) 'FilterTreeListBox')
    if ($treeLists.Count -ne 1) {
      throw "PROJECT_TREE_LIST_NOT_UNIQUE: found $($treeLists.Count)"
    }
    $tree = $treeLists[0]
    $items = $tree.FindAll(
      [System.Windows.Automation.TreeScope]::Descendants,
      (New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
        [System.Windows.Automation.ControlType]::ListItem))
    )
    $nodes = New-Object System.Collections.Generic.List[object]
    foreach ($item in $items) {
      $label = Find-ElementById @($item) '_textBlock'
      $labelText = if ($null -ne $label) { [string]$label.Current.Name } else { $null }
      $expandItems = @(Find-ElementsById @($item) 'ExpandCheckBox')
      $expanded = $null
      if ($expandItems.Count -eq 1) {
        $toggle = $null
        if ($expandItems[0].TryGetCurrentPattern(
            [System.Windows.Automation.TogglePattern]::Pattern, [ref]$toggle)) {
          $expanded = ($toggle.Current.ToggleState -eq [System.Windows.Automation.ToggleState]::On)
        }
      }
      $nodes.Add(@{
        label = $labelText
        automation_id = [string]$item.Current.AutomationId
        enabled = [bool]$item.Current.IsEnabled
        expanded = $expanded
      })
    }

    $filterControls = @(Find-ElementsById @($treeTab) 'FilterTreeControl')
    $filtersActive = $false
    if ($filterControls.Count -eq 1) {
      $texts = $filterControls[0].FindAll(
        [System.Windows.Automation.TreeScope]::Descendants,
        (New-Object System.Windows.Automation.PropertyCondition(
          [System.Windows.Automation.AutomationElement]::ControlTypeProperty,
          [System.Windows.Automation.ControlType]::Text))
      )
      foreach ($textElement in $texts) {
        if ([string]$textElement.Current.Name -match '^Filters active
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

    $buttonCondition = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)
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

  if ($Action -eq 'select-tool') {
    if (-not $ToolId) { throw 'select-tool requires -ToolId' }
    if ($ProcessId -eq 0 -and $procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }
    if ($procs.Count -ne 1) { throw "DIALUX_PROCESS_NOT_UNIQUE: found $($procs.Count)" }
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $windows = @(Get-ProcessWindows $procs[0].Id)
    $toolCandidates = @(Find-ElementsById $windows $ToolId)
    $toolMatches = @($toolCandidates | Where-Object {
      $_.Current.ControlType -eq [System.Windows.Automation.ControlType]::TabItem
    })
    if ($toolMatches.Count -ne 1) {
      throw "TOOL_TAB_NOT_UNIQUE: $ToolId matched $($toolMatches.Count) TabItem controls"
    }
    $toolTab = $toolMatches[0]
    if ($toolTab.Current.ControlType -ne [System.Windows.Automation.ControlType]::TabItem) {
      throw "TOOL_TAB_WRONG_CONTROL_TYPE: $ToolId"
    }
    if (-not $toolTab.Current.IsEnabled) { throw "TOOL_TAB_DISABLED: $ToolId" }
    $selectionPattern = $null
    if (-not $toolTab.TryGetCurrentPattern(
        [System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selectionPattern)) {
      throw "TOOL_TAB_SELECTION_PATTERN_UNAVAILABLE: $ToolId"
    }
    $selectionPattern.Select()
    Start-Sleep -Milliseconds 150
    $isSelected = [bool]$selectionPattern.Current.IsSelected
    if (-not $isSelected) { throw "TOOL_TAB_SELECTION_NOT_CONFIRMED: $ToolId" }
    $result.tool_selection = @{
      process_id = $procs[0].Id
      automation_id = $ToolId
      name = [string]$toolTab.Current.Name
      selected = $true
      project_modified = $false
      note = 'Selected the DIALux tool tab only; no geometry or project data was changed.'
    }
    $result.ok = $true
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 0
  }

  if ($Action -eq 'invoke-tool-action') {
    if (-not $ToolId -or -not $ToolActionId) {
      throw 'invoke-tool-action requires -ToolId and -ToolActionId'
    }
    if ($env:DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS -ne '1') {
      throw 'NATIVE_UI_ACTIONS_NOT_ENABLED: set DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1 for disposable-copy UI actions'
    }
    if (-not $env:DIALUX_AI_WORKSPACE) { throw 'WORKSPACE_NOT_CONFIGURED' }
    if ($procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }

    $approvedActions = @{
      'LuminaireArrangementTool' = @(
        'aid_DrawRectangle', 'aid_DrawPolygon', 'aid_DrawCircle', 'aid_DrawLine', 'aid_DrawPoint'
      )
      'SpaceTool' = @(
        'aid_AddRectangleContour', 'aid_AddCircleContour', 'aid_AddPolygonContour'
      )
      'OutputTreeTool' = @('aid_RenderProjectDocument')
    }
    if (-not $approvedActions.ContainsKey($ToolId) -or
        $ToolActionId -notin $approvedActions[$ToolId]) {
      throw "TOOL_ACTION_PAIR_NOT_ALLOWLISTED: $ToolId / $ToolActionId"
    }

    $target = $procs[0]
    $version = [string](Get-Item -LiteralPath $target.Path).VersionInfo.FileVersion
    if ($version.Trim() -ne '5.14.1.2') { throw "VERSION_UNSUPPORTED: $version" }

    $title = [string]$target.MainWindowTitle
    $titleMatch = [regex]::Match(
      $title, '^(?<project>.+?\.evo)\*?(?:\s+-\s+DIALux evo\b|$)',
      [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    if (-not $titleMatch.Success) {
      throw 'PROJECT_PATH_NOT_READABLE_FROM_TITLE: refusing native UI actions because the active document path cannot be verified'
    }
    $openPath = [System.IO.Path]::GetFullPath($titleMatch.Groups['project'].Value)
    $workspaceRoot = [System.IO.Path]::GetFullPath($env:DIALUX_AI_WORKSPACE)
    $copyRoot = [System.IO.Path]::GetFullPath((Join-Path $workspaceRoot 'working-copies'))
    $copyPath = [System.IO.Path]::GetFullPath($openPath)
    $copyPrefix = $copyRoot
    if (-not $copyPrefix.EndsWith([string][System.IO.Path]::DirectorySeparatorChar)) {
      $copyPrefix += [System.IO.Path]::DirectorySeparatorChar
    }
    if (-not $copyPath.StartsWith($copyPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or
        -not (Test-Path -LiteralPath $copyPath -PathType Leaf)) {
      throw "NOT_A_VERIFIED_WORKING_COPY: active document path is not inside $copyRoot"
    }

    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $windows = @(Get-ProcessWindows $target.Id)
    $toolMatches = @(Find-ElementsById $windows $ToolId)
    if ($toolMatches.Count -ne 1) {
      throw "TOOL_TAB_NOT_UNIQUE: $ToolId matched $($toolMatches.Count) controls"
    }
    $toolTab = $toolMatches[0]
    if ($toolTab.Current.ControlType -ne [System.Windows.Automation.ControlType]::TabItem) {
      throw "TOOL_TAB_WRONG_CONTROL_TYPE: $ToolId"
    }
    if (-not $toolTab.Current.IsEnabled) { throw "TOOL_TAB_DISABLED: $ToolId" }
    $selectionPattern = $null
    if (-not $toolTab.TryGetCurrentPattern(
        [System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selectionPattern)) {
      throw "TOOL_TAB_SELECTION_PATTERN_UNAVAILABLE: $ToolId"
    }
    if (-not $selectionPattern.Current.IsSelected) {
      throw "TOOL_TAB_NOT_SELECTED: select $ToolId first; no automatic mode switching is performed"
    }

    $actionMatches = @(Find-ElementsById @($toolTab) $ToolActionId)
    if ($actionMatches.Count -ne 1) {
      throw "TOOL_ACTION_NOT_UNIQUE: $ToolActionId matched $($actionMatches.Count) controls under $ToolId"
    }
    $actionButton = $actionMatches[0]
    if ($actionButton.Current.ControlType -ne [System.Windows.Automation.ControlType]::Button) {
      throw "TOOL_ACTION_WRONG_CONTROL_TYPE: $ToolActionId"
    }
    if (-not $actionButton.Current.IsEnabled) {
      throw "TOOL_ACTION_DISABLED: $ToolActionId"
    }
    $invokePattern = $null
    if (-not $actionButton.TryGetCurrentPattern(
        [System.Windows.Automation.InvokePattern]::Pattern, [ref]$invokePattern)) {
      throw "TOOL_ACTION_INVOKE_PATTERN_UNAVAILABLE: $ToolActionId"
    }

    $preInvokeName = [string]$actionButton.Current.Name
    $preInvokeEnabled = [bool]$actionButton.Current.IsEnabled
    $invokePattern.Invoke()

    $result.tool_action = @{
      process_id = $target.Id
      working_copy = $copyPath
      tool_id = $ToolId
      tool_action_id = $ToolActionId
      action_name = $preInvokeName
      pre_invoke_enabled = $preInvokeEnabled
      native_command_invoked = $true
      project_element_created = $false
      project_write_verified = $false
    }

    if ($ToolActionId -eq 'aid_RenderProjectDocument') {
      $reportReady = $false
      $printEnabled = $false
      $viewerFound = $false
      $deadline = (Get-Date).AddSeconds([Math]::Min(60, [Math]::Max(5, $WaitSeconds)))
      while ((Get-Date) -lt $deadline) {
        $windows = @(Get-ProcessWindows $target.Id)
        $viewers = @(Find-ElementsById $windows '_reportViewerControl')
        $printButtons = @(Find-ElementsById $windows 'ButtonPrintDocument')
        $viewerFound = ($viewers.Count -eq 1 -and
          $viewers[0].Current.ClassName -eq 'StiWpfViewerControl')
        $printEnabled = ($printButtons.Count -eq 1 -and
          $printButtons[0].Current.IsEnabled)
        if ($viewerFound -and $printEnabled) { $reportReady = $true; break }
        Start-Sleep -Milliseconds 500
      }
      $result.tool_action.report_view_ready = $reportReady
      $result.tool_action.report_viewer_found = $viewerFound
      $result.tool_action.print_button_enabled = $printEnabled
      $result.tool_action.pdf_export_performed = $false
      $result.tool_action.next_step = if ($reportReady) {
        'The native report preview is ready. Use DIALux Save as or Print to create the PDF; this action did not write a file.'
      } else {
        'The render command was invoked, but the native report viewer/Print control was not confirmed.'
      }
    } else {
      $result.tool_action.viewport_gesture_required = $true
      $result.tool_action.scene_interaction_completed = $false
      $result.tool_action.next_step = (
        'DIALux draw/place mode is armed. A user must interact with the 3D viewport to define geometry/placement. ' +
        'No screen coordinates were guessed and no object creation is claimed.'
      )
    }

    $result.ok = $true
    $result | ConvertTo-Json -Depth 8 -Compress
    exit 0
  }

  if ($Action -eq 'calculate') {
    # Fails closed: every precondition must hold before anything is pressed.
    if ($env:DIALUX_AI_ALLOW_CALCULATION -ne '1') { throw 'CALCULATION_NOT_ENABLED' }
    if (-not $env:DIALUX_AI_WORKSPACE) { throw 'WORKSPACE_NOT_CONFIGURED' }
    if ($procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }
    $target = $procs[0]
    $version = [string](Get-Item -LiteralPath $target.Path).VersionInfo.FileVersion
    if ($version.Trim() -ne '5.14.1.2') { throw "VERSION_UNSUPPORTED: $version" }

    $title = [string]$target.MainWindowTitle
    $titleMatch = [regex]::Match(
      $title, '^(?<project>.+?\.evo)\*?(?:\s+-\s+DIALux evo\b|$)',
      [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    if (-not $titleMatch.Success) {
      throw 'PROJECT_PATH_NOT_READABLE_FROM_TITLE: refusing calculation because the active document path cannot be verified'
    }
    $openPath = [System.IO.Path]::GetFullPath($titleMatch.Groups['project'].Value)
    $workspaceRoot = [System.IO.Path]::GetFullPath($env:DIALUX_AI_WORKSPACE)
    $copyRoot = [System.IO.Path]::GetFullPath((Join-Path $workspaceRoot 'working-copies'))
    $copyPath = [System.IO.Path]::GetFullPath($openPath)
    $copyPrefix = $copyRoot
    if (-not $copyPrefix.EndsWith([string][System.IO.Path]::DirectorySeparatorChar)) {
      $copyPrefix += [System.IO.Path]::DirectorySeparatorChar
    }
    if (-not $copyPath.StartsWith($copyPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or
        -not (Test-Path -LiteralPath $copyPath -PathType Leaf)) {
      throw "NOT_A_VERIFIED_WORKING_COPY: active document path is not inside $copyRoot"
    }

    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $windows = @(Get-ProcessWindows $target.Id)
    $buttons = @(Find-ElementsById $windows 'CommonCalculationButton')
    if ($buttons.Count -ne 1) { throw "CALCULATION_BUTTON_NOT_UNIQUE: found $($buttons.Count)" }
    if ($buttons[0].Current.ControlType -ne [System.Windows.Automation.ControlType]::Button) {
      throw 'CALCULATION_CONTROL_WRONG_TYPE'
    }
    if (-not $buttons[0].Current.IsEnabled) { throw 'CALCULATION_BUTTON_DISABLED' }

    $labels = @(Find-ElementsById @($buttons[0]) 'CalculationCommandText')
    if ($labels.Count -ne 1) {
      throw "CALCULATION_LABEL_NOT_UNIQUE: found $($labels.Count)"
    }
    $calculationLabel = $labels[0]
    if ($calculationLabel.Current.ControlType -ne [System.Windows.Automation.ControlType]::Text) {
      throw 'CALCULATION_LABEL_WRONG_CONTROL_TYPE'
    }
    $labelBefore = [string]$calculationLabel.Current.Name
    $labelDuring = $null
    $labelAfter = $null

    Invoke-UIAElement $buttons[0]
    $startedSignal = $false
    $idleSignal = $false
    $labelTransitionObserved = $false
    $observedEnabled = $null
    $watchStart = Get-Date
    $startDeadline = $watchStart.AddSeconds([Math]::Min(10, $WaitSeconds))
    while ((Get-Date) -lt $startDeadline) {
      try {
        $observedEnabled = [bool]$buttons[0].Current.IsEnabled
        $labelDuring = [string]$calculationLabel.Current.Name
      } catch {
        $observedEnabled = $null
        $labelDuring = $null
      }
      if ($null -ne $labelDuring -and $labelDuring -ne $labelBefore) {
        $labelTransitionObserved = $true
      }
      if ($labelDuring -match '(?i)cancel calculation' -or
          $labelTransitionObserved -or $observedEnabled -eq $false) {
        $startedSignal = $true
        break
      }
      Start-Sleep -Milliseconds 250
    }

    if ($startedSignal) {
      $idleDeadline = (Get-Date).AddSeconds($WaitSeconds)
      while ((Get-Date) -lt $idleDeadline) {
        try {
          $observedEnabled = [bool]$buttons[0].Current.IsEnabled
          $labelAfter = [string]$calculationLabel.Current.Name
        } catch {
          $observedEnabled = $null
          $labelAfter = $null
        }
        if ($observedEnabled -eq $true -and
            $null -ne $labelAfter -and
            $labelAfter -notmatch '(?i)cancel calculation') {
          $idleSignal = $true
          break
        }
        Start-Sleep -Milliseconds 500
      }
    } else {
      try {
        $observedEnabled = [bool]$buttons[0].Current.IsEnabled
        $labelAfter = [string]$calculationLabel.Current.Name
      } catch {
        $observedEnabled = $null
        $labelAfter = $null
      }
    }

    $status = 'invoked_but_lifecycle_not_observed'
    if ($startedSignal -and $idleSignal) {
      $status = 'calculation_label_and_button_returned_to_idle'
    } elseif ($startedSignal) {
      $status = 'calculation_started_signal_observed_but_idle_not_observed'
    }
    $result.calculation = @{
      process_id = $target.Id
      working_copy = $copyPath
      button_automation_id = 'CommonCalculationButton'
      label_automation_id = 'CalculationCommandText'
      button_label_before = $labelBefore
      button_label_during = $labelDuring
      button_label_after = $labelAfter
      label_transition_observed = $labelTransitionObserved
      pre_invoke_enabled = $true
      post_observed_enabled = $observedEnabled
      start_signal_observed = $startedSignal
      idle_signal_observed = $idleSignal
      wait_seconds = $WaitSeconds
      status = $status
      completion_verified = $false
      native_result_readback_required = $true
      note = 'DIALux documents a Cancel calculation label during calculation. A label/button return-to-idle cycle is only a UI lifecycle signal and does not prove successful results.'
    }
    $result.ok = $true
    $result | ConvertTo-Json -Depth 8 -Compress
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
          $filtersActive = $true
          break
        }
      }
    }

    $result.project_tree = @{
      process_id = $target.Id
      filters_active = $filtersActive
      visible_node_count = $nodes.Count
      nodes = $nodes.ToArray()
      source = 'DIALux ProjectTreeTool/FilterTreeListBox'
      read_only = $true
      completeness = if ($filtersActive) {
        'filtered_visible_items_only'
      } else {
        'visible_items_only; expand collapsed groups before assuming completeness'
      }
      note = 'No tree filters were reset and no nodes were expanded or changed by this read.'
    }
    $result.ok = $true
    $result | ConvertTo-Json -Depth 8 -Compress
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

    $buttonCondition = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Button)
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

  if ($Action -eq 'select-tool') {
    if (-not $ToolId) { throw 'select-tool requires -ToolId' }
    if ($ProcessId -eq 0 -and $procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }
    if ($procs.Count -ne 1) { throw "DIALUX_PROCESS_NOT_UNIQUE: found $($procs.Count)" }
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $windows = @(Get-ProcessWindows $procs[0].Id)
    $toolMatches = @(Find-ElementsById $windows $ToolId)
    if ($toolMatches.Count -ne 1) { throw "TOOL_TAB_NOT_UNIQUE: $ToolId matched $($toolMatches.Count) controls" }
    $toolTab = $toolMatches[0]
    if ($toolTab.Current.ControlType -ne [System.Windows.Automation.ControlType]::TabItem) {
      throw "TOOL_TAB_WRONG_CONTROL_TYPE: $ToolId"
    }
    if (-not $toolTab.Current.IsEnabled) { throw "TOOL_TAB_DISABLED: $ToolId" }
    $selectionPattern = $null
    if (-not $toolTab.TryGetCurrentPattern(
        [System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selectionPattern)) {
      throw "TOOL_TAB_SELECTION_PATTERN_UNAVAILABLE: $ToolId"
    }
    $selectionPattern.Select()
    Start-Sleep -Milliseconds 150
    $isSelected = [bool]$selectionPattern.Current.IsSelected
    if (-not $isSelected) { throw "TOOL_TAB_SELECTION_NOT_CONFIRMED: $ToolId" }
    $result.tool_selection = @{
      process_id = $procs[0].Id
      automation_id = $ToolId
      name = [string]$toolTab.Current.Name
      selected = $true
      project_modified = $false
      note = 'Selected the DIALux tool tab only; no geometry or project data was changed.'
    }
    $result.ok = $true
    $result | ConvertTo-Json -Depth 6 -Compress
    exit 0
  }

  if ($Action -eq 'invoke-tool-action') {
    if (-not $ToolId -or -not $ToolActionId) {
      throw 'invoke-tool-action requires -ToolId and -ToolActionId'
    }
    if ($env:DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS -ne '1') {
      throw 'NATIVE_UI_ACTIONS_NOT_ENABLED: set DIALUX_AI_ALLOW_NATIVE_UI_ACTIONS=1 for disposable-copy UI actions'
    }
    if (-not $env:DIALUX_AI_WORKSPACE) { throw 'WORKSPACE_NOT_CONFIGURED' }
    if ($procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }

    $approvedActions = @{
      'LuminaireArrangementTool' = @(
        'aid_DrawRectangle', 'aid_DrawPolygon', 'aid_DrawCircle', 'aid_DrawLine', 'aid_DrawPoint'
      )
      'SpaceTool' = @(
        'aid_AddRectangleContour', 'aid_AddCircleContour', 'aid_AddPolygonContour'
      )
      'OutputTreeTool' = @('aid_RenderProjectDocument')
    }
    if (-not $approvedActions.ContainsKey($ToolId) -or
        $ToolActionId -notin $approvedActions[$ToolId]) {
      throw "TOOL_ACTION_PAIR_NOT_ALLOWLISTED: $ToolId / $ToolActionId"
    }

    $target = $procs[0]
    $version = [string](Get-Item -LiteralPath $target.Path).VersionInfo.FileVersion
    if ($version.Trim() -ne '5.14.1.2') { throw "VERSION_UNSUPPORTED: $version" }

    $title = [string]$target.MainWindowTitle
    $titleMatch = [regex]::Match(
      $title, '^(?<project>.+?\.evo)\*?(?:\s+-\s+DIALux evo\b|$)',
      [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    if (-not $titleMatch.Success) {
      throw 'PROJECT_PATH_NOT_READABLE_FROM_TITLE: refusing native UI actions because the active document path cannot be verified'
    }
    $openPath = [System.IO.Path]::GetFullPath($titleMatch.Groups['project'].Value)
    $workspaceRoot = [System.IO.Path]::GetFullPath($env:DIALUX_AI_WORKSPACE)
    $copyRoot = [System.IO.Path]::GetFullPath((Join-Path $workspaceRoot 'working-copies'))
    $copyPath = [System.IO.Path]::GetFullPath($openPath)
    $copyPrefix = $copyRoot
    if (-not $copyPrefix.EndsWith([string][System.IO.Path]::DirectorySeparatorChar)) {
      $copyPrefix += [System.IO.Path]::DirectorySeparatorChar
    }
    if (-not $copyPath.StartsWith($copyPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or
        -not (Test-Path -LiteralPath $copyPath -PathType Leaf)) {
      throw "NOT_A_VERIFIED_WORKING_COPY: active document path is not inside $copyRoot"
    }

    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $windows = @(Get-ProcessWindows $target.Id)
    $toolMatches = @(Find-ElementsById $windows $ToolId)
    if ($toolMatches.Count -ne 1) {
      throw "TOOL_TAB_NOT_UNIQUE: $ToolId matched $($toolMatches.Count) controls"
    }
    $toolTab = $toolMatches[0]
    if ($toolTab.Current.ControlType -ne [System.Windows.Automation.ControlType]::TabItem) {
      throw "TOOL_TAB_WRONG_CONTROL_TYPE: $ToolId"
    }
    if (-not $toolTab.Current.IsEnabled) { throw "TOOL_TAB_DISABLED: $ToolId" }
    $selectionPattern = $null
    if (-not $toolTab.TryGetCurrentPattern(
        [System.Windows.Automation.SelectionItemPattern]::Pattern, [ref]$selectionPattern)) {
      throw "TOOL_TAB_SELECTION_PATTERN_UNAVAILABLE: $ToolId"
    }
    if (-not $selectionPattern.Current.IsSelected) {
      throw "TOOL_TAB_NOT_SELECTED: select $ToolId first; no automatic mode switching is performed"
    }

    $actionMatches = @(Find-ElementsById @($toolTab) $ToolActionId)
    if ($actionMatches.Count -ne 1) {
      throw "TOOL_ACTION_NOT_UNIQUE: $ToolActionId matched $($actionMatches.Count) controls under $ToolId"
    }
    $actionButton = $actionMatches[0]
    if ($actionButton.Current.ControlType -ne [System.Windows.Automation.ControlType]::Button) {
      throw "TOOL_ACTION_WRONG_CONTROL_TYPE: $ToolActionId"
    }
    if (-not $actionButton.Current.IsEnabled) {
      throw "TOOL_ACTION_DISABLED: $ToolActionId"
    }
    $invokePattern = $null
    if (-not $actionButton.TryGetCurrentPattern(
        [System.Windows.Automation.InvokePattern]::Pattern, [ref]$invokePattern)) {
      throw "TOOL_ACTION_INVOKE_PATTERN_UNAVAILABLE: $ToolActionId"
    }

    $preInvokeName = [string]$actionButton.Current.Name
    $preInvokeEnabled = [bool]$actionButton.Current.IsEnabled
    $invokePattern.Invoke()

    $result.tool_action = @{
      process_id = $target.Id
      working_copy = $copyPath
      tool_id = $ToolId
      tool_action_id = $ToolActionId
      action_name = $preInvokeName
      pre_invoke_enabled = $preInvokeEnabled
      native_command_invoked = $true
      project_element_created = $false
      project_write_verified = $false
    }

    if ($ToolActionId -eq 'aid_RenderProjectDocument') {
      $reportReady = $false
      $printEnabled = $false
      $viewerFound = $false
      $deadline = (Get-Date).AddSeconds([Math]::Min(60, [Math]::Max(5, $WaitSeconds)))
      while ((Get-Date) -lt $deadline) {
        $windows = @(Get-ProcessWindows $target.Id)
        $viewers = @(Find-ElementsById $windows '_reportViewerControl')
        $printButtons = @(Find-ElementsById $windows 'ButtonPrintDocument')
        $viewerFound = ($viewers.Count -eq 1 -and
          $viewers[0].Current.ClassName -eq 'StiWpfViewerControl')
        $printEnabled = ($printButtons.Count -eq 1 -and
          $printButtons[0].Current.IsEnabled)
        if ($viewerFound -and $printEnabled) { $reportReady = $true; break }
        Start-Sleep -Milliseconds 500
      }
      $result.tool_action.report_view_ready = $reportReady
      $result.tool_action.report_viewer_found = $viewerFound
      $result.tool_action.print_button_enabled = $printEnabled
      $result.tool_action.pdf_export_performed = $false
      $result.tool_action.next_step = if ($reportReady) {
        'The native report preview is ready. Use DIALux Save as or Print to create the PDF; this action did not write a file.'
      } else {
        'The render command was invoked, but the native report viewer/Print control was not confirmed.'
      }
    } else {
      $result.tool_action.viewport_gesture_required = $true
      $result.tool_action.scene_interaction_completed = $false
      $result.tool_action.next_step = (
        'DIALux draw/place mode is armed. A user must interact with the 3D viewport to define geometry/placement. ' +
        'No screen coordinates were guessed and no object creation is claimed.'
      )
    }

    $result.ok = $true
    $result | ConvertTo-Json -Depth 8 -Compress
    exit 0
  }

  if ($Action -eq 'calculate') {
    # Fails closed: every precondition must hold before anything is pressed.
    if ($env:DIALUX_AI_ALLOW_CALCULATION -ne '1') { throw 'CALCULATION_NOT_ENABLED' }
    if (-not $env:DIALUX_AI_WORKSPACE) { throw 'WORKSPACE_NOT_CONFIGURED' }
    if ($procs.Count -ne 1) {
      throw "AMBIGUOUS_DIALUX_PROCESS: found $($procs.Count) instances; pass -ProcessId"
    }
    $target = $procs[0]
    $version = [string](Get-Item -LiteralPath $target.Path).VersionInfo.FileVersion
    if ($version.Trim() -ne '5.14.1.2') { throw "VERSION_UNSUPPORTED: $version" }

    $title = [string]$target.MainWindowTitle
    $titleMatch = [regex]::Match(
      $title, '^(?<project>.+?\.evo)\*?(?:\s+-\s+DIALux evo\b|$)',
      [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)
    if (-not $titleMatch.Success) {
      throw 'PROJECT_PATH_NOT_READABLE_FROM_TITLE: refusing calculation because the active document path cannot be verified'
    }
    $openPath = [System.IO.Path]::GetFullPath($titleMatch.Groups['project'].Value)
    $workspaceRoot = [System.IO.Path]::GetFullPath($env:DIALUX_AI_WORKSPACE)
    $copyRoot = [System.IO.Path]::GetFullPath((Join-Path $workspaceRoot 'working-copies'))
    $copyPath = [System.IO.Path]::GetFullPath($openPath)
    $copyPrefix = $copyRoot
    if (-not $copyPrefix.EndsWith([string][System.IO.Path]::DirectorySeparatorChar)) {
      $copyPrefix += [string][System.IO.Path]::DirectorySeparatorChar
    }
    if (-not $copyPath.StartsWith($copyPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or
        -not (Test-Path -LiteralPath $copyPath -PathType Leaf)) {
      throw "NOT_A_VERIFIED_WORKING_COPY: active document path is not inside $copyRoot"
    }

    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
    $windows = @(Get-ProcessWindows $target.Id)
    $buttons = @(Find-ElementsById $windows 'CommonCalculationButton')
    if ($buttons.Count -ne 1) { throw "CALCULATION_BUTTON_NOT_UNIQUE: found $($buttons.Count)" }
    if ($buttons[0].Current.ControlType -ne [System.Windows.Automation.ControlType]::Button) {
      throw 'CALCULATION_CONTROL_WRONG_TYPE'
    }
    if (-not $buttons[0].Current.IsEnabled) { throw 'CALCULATION_BUTTON_DISABLED' }

    Invoke-UIAElement $buttons[0]
    $startedSignal = $false
    $idleSignal = $false
    $observedEnabled = $null
    $watchStart = Get-Date
    $startDeadline = $watchStart.AddSeconds([Math]::Min(10, $WaitSeconds))
    while ((Get-Date) -lt $startDeadline) {
      try { $observedEnabled = [bool]$buttons[0].Current.IsEnabled } catch { $observedEnabled = $null }
      if ($observedEnabled -eq $false) { $startedSignal = $true; break }
      Start-Sleep -Milliseconds 250
    }

    if ($startedSignal) {
      $idleDeadline = (Get-Date).AddSeconds($WaitSeconds)
      while ((Get-Date) -lt $idleDeadline) {
        try { $observedEnabled = [bool]$buttons[0].Current.IsEnabled } catch { $observedEnabled = $null }
        if ($observedEnabled -eq $true) { $idleSignal = $true; break }
        Start-Sleep -Milliseconds 500
      }
    } else {
      try { $observedEnabled = [bool]$buttons[0].Current.IsEnabled } catch { $observedEnabled = $null }
    }

    $status = 'invoked_but_lifecycle_not_observed'
    if ($startedSignal -and $idleSignal) {
      $status = 'button_disabled_then_reenabled'
    } elseif ($startedSignal) {
      $status = 'button_still_disabled_or_unreadable_at_timeout'
    }
    $result.calculation = @{
      process_id = $target.Id
      working_copy = $copyPath
      button_automation_id = 'CommonCalculationButton'
      pre_invoke_enabled = $true
      post_observed_enabled = $observedEnabled
      start_signal_observed = $startedSignal
      idle_signal_observed = $idleSignal
      wait_seconds = $WaitSeconds
      status = $status
      completion_verified = $false
      native_result_readback_required = $true
      note = 'A disabled-to-enabled button cycle is only a UI lifecycle signal. It does not prove successful completion or validate native lighting results.'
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
