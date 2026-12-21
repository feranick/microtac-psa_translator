# Run in the FLEX desktop with the saved SOP chooser already visible.
# Read list contents only. No selections, focus changes, menu actions or clicks.
param([switch]$IncludeCurrent)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
if (-not ('FlexComboRead' -as [type])) {
    Add-Type @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class FlexComboRead {
    [DllImport("user32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    private static extern IntPtr SendMessageTimeout(IntPtr window, uint msg, IntPtr index,
        StringBuilder buffer, uint flags, uint timeout, out IntPtr result);
    public static int Read(IntPtr window, uint msg, int index, StringBuilder buffer) {
        if (msg != 0x146 && msg != 0x148 && msg != 0x149) throw new ArgumentException();
        IntPtr result;
        if (SendMessageTimeout(window, msg, (IntPtr)index, buffer, 2, 1500, out result) == IntPtr.Zero
            || result.ToInt64() < 0) throw new InvalidOperationException("FLEX chooser unavailable");
        return result.ToInt32();
    }
}
'@
}
$flex = @(Get-Process -Name FLEXUserInterface)
if ($flex.Count -ne 1) { throw 'Expected one FLEX session.' }
$root = [System.Windows.Automation.AutomationElement]::RootElement
$filter = New-Object System.Windows.Automation.PropertyCondition ([System.Windows.Automation.AutomationElement]::ProcessIdProperty), $flex[0].Id
$windows = @($root.FindAll([System.Windows.Automation.TreeScope]::Children, $filter))
$visible = @(foreach ($window in $windows) {
    $window.FindAll([System.Windows.Automation.TreeScope]::Subtree, $filter) |
        Where-Object { -not $_.Current.IsOffscreen }
})
if (@($visible | Where-Object { $_.Current.Name -eq 'Select Saved SOP' }).Count -ne 1) {
    throw 'Expected the Select Saved SOP chooser on the current desktop.'
}
function Read-CurrentSop {
    $group = @($visible | Where-Object { $_.Current.Name -eq 'Current SOP' -and $_.Current.IsEnabled })
    if ($group.Count -ne 1) { throw 'Open Measurement SOP with no other dialog over it.' }
    $children = @($group[0].FindAll([System.Windows.Automation.TreeScope]::Children,
        [System.Windows.Automation.Condition]::TrueCondition) | Where-Object {
            $_.Current.IsEnabled -and -not $_.Current.IsOffscreen -and $_.Current.ClassName -match 'STATIC'
        })
    $values = @{}
    foreach ($key in @('Base SOP:', 'User Modified:')) {
        $labels = @($children | Where-Object { $_.Current.Name -ceq $key })
        if ($labels.Count -ne 1) { throw "Missing or ambiguous label $key" }
        $label = $labels[0].Current.BoundingRectangle
        $candidates = @(foreach ($child in $children) {
            $rect = $child.Current.BoundingRectangle
            $dy = [Math]::Abs(($label.Top + $label.Height/2) - ($rect.Top + $rect.Height/2))
            # FLEX's label overlaps its value by three pixels at the commissioned DPI.
            if ($rect.Left -gt ($label.Left + $label.Width/2) -and $dy -lt $label.Height/2) {
                $child.Current.Name.Trim()
            }
        })
        if ($candidates.Count -ne 1 -or -not $candidates[0]) { throw "Missing or ambiguous value for $key" }
        $values[$key] = $candidates[0]
    }
    if ($values['User Modified:'] -cnotin @('YES','NO')) { throw 'Unknown User Modified state.' }
    [ordered]@{base_sop=$values['Base SOP:']; user_modified=($values['User Modified:'] -ceq 'YES')}
}
if ($IncludeCurrent) { $before = Read-CurrentSop }
$lists = @(foreach ($element in $visible) {
    $control = $element.Current
    if ($control.ClassName -notmatch 'COMBOBOX' -or -not $control.IsEnabled) { continue }
    $handle = [IntPtr]$control.NativeWindowHandle
    $count = [FlexComboRead]::Read($handle, 0x146, 0, $null)
    if ($count -lt 1 -or $count -gt 2000) { throw 'Empty or unexpected chooser.' }
    $items = @(for ($i = 0; $i -lt $count; $i++) {
        $length = [FlexComboRead]::Read($handle, 0x149, $i, $null)
        if ($length -gt 4095) { throw 'Unexpected item length.' }
        $buffer = New-Object System.Text.StringBuilder 4096
        $actual = [FlexComboRead]::Read($handle, 0x148, $i, $buffer)
        if ($actual -ne $buffer.Length -or $actual -gt $length) { throw 'Chooser changed.' }
        [ordered]@{ index = $i; text = $buffer.ToString() }
    })
    if ([FlexComboRead]::Read($handle, 0x146, 0, $null) -ne $count) { throw 'Chooser changed.' }
    [ordered]@{ count = $count; items = $items }
})
if ($lists.Count -ne 2) { throw 'Expected exactly two FLEX SOP lists.' }
if ($IncludeCurrent) {
    $current = Read-CurrentSop
    if ($before.base_sop -cne $current.base_sop -or $before.user_modified -ne $current.user_modified) {
        throw 'Current SOP changed while reading.'
    }
    $current['observed_at'] = Get-Date -Format o
    $current['lists'] = $lists
    ConvertTo-Json -InputObject $current -Depth 6 -Compress
} else {
    ConvertTo-Json -InputObject $lists -Depth 5
}
