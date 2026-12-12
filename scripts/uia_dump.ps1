<#
.SYNOPSIS
  READ-ONLY UI Automation tree dump for a running process (default: DIALux).
.DESCRIPTION
  Only reads properties (Name, ControlType, AutomationId, ClassName, patterns supported, IsEnabled).
  Never calls Invoke/SetValue/Expand/Select or sends input. Does not launch anything.
  Output: text outline to stdout or -OutFile. Use -MaxDepth / -MaxNodes to bound the walk.
  Privacy: Names may contain project titles/paths; review before committing output.
#>
[CmdletBinding()]
param(
  [string]$ProcessName = 'DIALux_x64',
  [int]$MaxDepth = 6,
  [int]$MaxNodes = 1500,
  [string]$OutFile
)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$procs = @(Get-Process -Name $ProcessName -ErrorAction SilentlyContinue)
if ($procs.Count -eq 0) { Write-Output "NOT_RUNNING: process '$ProcessName' not found"; exit 2 }

$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("# UIA dump $(Get-Date -Format s) process=$ProcessName pids=$($procs.Id -join ',')")
$script:count = 0
$walker = [System.Windows.Automation.TreeWalker]::ControlViewWalker

function Walk($el, $depth) {
  if ($script:count -ge $MaxNodes -or $depth -gt $MaxDepth) { return }
  $script:count++
  $c = $el.Current
  $pat = ($el.GetSupportedPatterns() | ForEach-Object { $_.ProgrammaticName -replace 'Identifiers\.Pattern','' }) -join '|'
  $lines.Add(('{0}{1} | name="{2}" | id="{3}" | class="{4}" | enabled={5} | patterns={6}' -f ('  ' * $depth), $c.ControlType.ProgrammaticName.Replace('ControlType.',''), $c.Name, $c.AutomationId, $c.ClassName, $c.IsEnabled, $pat))
  $child = $walker.GetFirstChild($el)
  while ($child -ne $null) { Walk $child ($depth + 1); $child = $walker.GetNextSibling($child) }
}

foreach ($p in $procs) {
  $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ProcessIdProperty, $p.Id)
  $wins = [System.Windows.Automation.AutomationElement]::RootElement.FindAll([System.Windows.Automation.TreeScope]::Children, $cond)
  $lines.Add("pid=$($p.Id) topLevelWindows=$($wins.Count) mainWindowTitle=""$($p.MainWindowTitle)""")
  foreach ($w in $wins) { Walk $w 0 }
}
$lines.Add("# nodes=$script:count (limit $MaxNodes, depth $MaxDepth)")
if ($OutFile) { $lines | Set-Content -Encoding utf8 $OutFile } else { $lines }
