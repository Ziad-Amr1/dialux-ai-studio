<#
.SYNOPSIS
  SAFE menu probe: expands a top-level menu item (and optionally one submenu) via ExpandCollapsePattern,
  lists the child items with enabled state, then collapses it. Never invokes a menu command.
.EXAMPLE
  scripts\uia_menu.ps1 -Menu File -Sub Export
#>
param([string]$ProcessName='DIALux_x64',[string]$Menu='File',[string]$Sub,[string]$OutFile)
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$AE=[System.Windows.Automation.AutomationElement]; $out=New-Object System.Collections.Generic.List[string]
$p=Get-Process -Name $ProcessName -ErrorAction Stop | select -First 1
$win=$AE::RootElement.FindFirst('Children',(New-Object System.Windows.Automation.PropertyCondition($AE::ProcessIdProperty,$p.Id)))
if(-not $win){ 'NO_WINDOW'; exit 2 }
function Find($root,$name){ $c=New-Object System.Windows.Automation.AndCondition((New-Object System.Windows.Automation.PropertyCondition($AE::ControlTypeProperty,[System.Windows.Automation.ControlType]::MenuItem)),(New-Object System.Windows.Automation.PropertyCondition($AE::NameProperty,$name))); $root.FindFirst('Descendants',$c) }
function List($el,$label){
  $kids=$el.FindAll('Children',[System.Windows.Automation.Condition]::TrueCondition)
  $out.Add("-- items under $label")
  foreach($k in $kids){ $c=$k.Current; if($c.ControlType.ProgrammaticName -match 'MenuItem|Separator'){ $out.Add(("  {0} | name=`"{1}`" | id=`"{2}`" | enabled={3}" -f $c.ControlType.ProgrammaticName.Replace('ControlType.',''),$c.Name,$c.AutomationId,$c.IsEnabled)) } }
}
$m=Find $win $Menu
if(-not $m){ "menu '$Menu' not found"; exit 3 }
$ec=$m.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern)
$ec.Expand(); Start-Sleep -Milliseconds 700
# popup items may live under the menu item or a popup window; search whole app window and popups
$popup=$AE::RootElement.FindAll('Children',(New-Object System.Windows.Automation.PropertyCondition($AE::ProcessIdProperty,$p.Id)))
List $m $Menu
foreach($w in $popup){ if($w -ne $win){ List $w ("popup "+$w.Current.ClassName) } }
if($Sub){ $s=Find $win $Sub; if($s){ try{ $s.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Expand(); Start-Sleep -Milliseconds 700; List $s $Sub; foreach($w in $AE::RootElement.FindAll('Children',(New-Object System.Windows.Automation.PropertyCondition($AE::ProcessIdProperty,$p.Id)))){ if($w -ne $win){ List $w ("popup "+$w.Current.ClassName) } }; $s.GetCurrentPattern([System.Windows.Automation.ExpandCollapsePattern]::Pattern).Collapse() }catch{ $out.Add("sub expand failed: $($_.Exception.Message)") } } else { $out.Add("sub '$Sub' not found") } }
$ec.Collapse()
if($OutFile){ $out | Set-Content -Encoding utf8 $OutFile } else { $out }
