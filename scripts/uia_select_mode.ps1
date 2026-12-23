<#
.SYNOPSIS
  Switches DIALux to a named top-level MODE tab (SelectionItemPattern.Select). Mode switching only changes the view;
  it does not edit, save, import, export or calculate. Allow-listed mode names only.
.EXAMPLE
  scripts\uia_select_mode.ps1 -Mode ExportMode
#>
param([Parameter(Mandatory)][ValidateSet('ProjectInfoMode','BuildingConstructionMode','LightingDesignMode','ResultMode','ExportMode','OutputMode')][string]$Mode,[string]$ProcessName='DIALux_x64')
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$AE=[System.Windows.Automation.AutomationElement]
$proc=Get-Process -Name $ProcessName | select -First 1
$win=$AE::RootElement.FindFirst('Children',(New-Object System.Windows.Automation.PropertyCondition($AE::ProcessIdProperty,$proc.Id)))
$tabs=$win.FindAll('Descendants',(New-Object System.Windows.Automation.PropertyCondition($AE::ControlTypeProperty,[System.Windows.Automation.ControlType]::TabItem)))
foreach($t in $tabs){ if($t.Current.Name -like "*InteractionModes*$Mode"){ $t.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select(); "SELECTED $($t.Current.Name)"; exit 0 } }
"MODE_NOT_FOUND $Mode"; exit 3
