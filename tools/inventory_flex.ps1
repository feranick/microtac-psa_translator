# Run in the operator's desktop. Only enumerate controls already exposed by FLEX.
param([Parameter(Mandatory=$true)][string]$OutputPath, [switch]$CaptureNavigation, [switch]$Library)
$ErrorActionPreference = 'Stop'
trap { $_ | Out-String | Out-File ($OutputPath+'.err'); exit 1 }
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type @'
using System;
using System.Runtime.InteropServices;
using System.Text;
public static class FlexLabels {
    [DllImport("user32.dll")]
    public static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")]
    public static extern bool PrintWindow(IntPtr hwnd, IntPtr hdc, uint flags);
    [DllImport("user32.dll")]
    public static extern IntPtr OpenInputDesktop(int flags, bool inherit, int access);
    [DllImport("user32.dll")]
    public static extern bool CloseDesktop(IntPtr desktop);
    [DllImport("oleacc.dll")]
    public static extern int AccessibleObjectFromWindow(IntPtr hwnd, uint id, ref Guid iid,
        [MarshalAs(UnmanagedType.Interface)] out object accessible);
    public static object Client(IntPtr h) {
        object result;
        Guid g = new Guid("618736e0-3c3d-11cf-810c-00aa00389b71");
        AccessibleObjectFromWindow(h, 0xfffffffc, ref g, out result);
        return result;
    }
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    public static extern int GetWindowText(IntPtr hwnd, StringBuilder text, int length);
    [DllImport("user32.dll")]
    public static extern IntPtr GetMenu(IntPtr hwnd);
    [DllImport("user32.dll")]
    public static extern IntPtr GetSubMenu(IntPtr menu, int index);
    [DllImport("user32.dll")]
    public static extern int GetMenuItemCount(IntPtr menu);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    public static extern int GetMenuString(IntPtr menu, int index, StringBuilder text, int length, int flags);
}
'@
function Read-Items($parent,[string]$prefix,[int]$depth) {
    if ($depth -ge 5) { return }
    for ($i=1; $i -le [Math]::Min(100,[int]$parent.accChildCount); $i++) {
        try {
            $item = $parent.accChild($i)
            if (!$item) { continue }
            $name = $item.accName(0)
            $role = $item.accRole(0)
            if ($role -in 9,33,34,44) { continue }
            [ordered]@{name=$name; parent=$prefix; role=$role; state=$item.accState(0)
                help=$item.accHelp(0); action=$item.accDefaultAction(0)}
            Read-Items $item ($prefix + $name + '/') ($depth+1)
        } catch { continue }
    }
}
function Read-Menu([IntPtr]$Menu, [string]$Prefix) {
    for ($i=0; $i -lt [FlexLabels]::GetMenuItemCount($Menu); $i++) {
        $text = New-Object System.Text.StringBuilder 512
        [void][FlexLabels]::GetMenuString($Menu,$i,$text,512,1024)
        $path = $Prefix + $text.ToString()
        if ($text.Length) { $path }
        $child = [FlexLabels]::GetSubMenu($Menu,$i)
        if ($child -ne [IntPtr]::Zero) { Read-Menu $child ($path + ' > ') }
    }
}
if ($Library) { return }
$desktop = [FlexLabels]::OpenInputDesktop(0,$false,1)
$accessible = $desktop -ne [IntPtr]::Zero
if ($accessible) { [void][FlexLabels]::CloseDesktop($desktop) }
$session = (Get-Process -Id $PID).SessionId
$flex = @(Get-Process FLEXUserInterface | Where-Object SessionId -eq $session)
if ($flex.Count -ne 1 -or !$session) { throw 'Expected one FLEX instance in this desktop.' }
$filter = New-Object System.Windows.Automation.PropertyCondition(
    [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $flex[0].Id)
$scope = [System.Windows.Automation.TreeScope]
$windows = [System.Windows.Automation.AutomationElement]::RootElement.FindAll($scope::Children, $filter)
if (!$windows.Count) { throw 'No FLEX windows on this desktop.' }
$controls = @(foreach ($window in $windows) {
    foreach ($element in $window.FindAll($scope::Subtree, $filter)) {
        $c = $element.Current
        $type = $c.ControlType.ProgrammaticName.Split('.')[-1]
        $rect = $c.BoundingRectangle
        $label = if ($type -in 'Button','Menu','MenuItem','CheckBox','RadioButton','TabItem','ToolBar','Group','SplitButton') { $c.Name }
        if ($type -eq 'Window' -or $c.ClassName -match 'WindowsForms10[.](BUTTON|STATIC)[.]') {
            $text = New-Object System.Text.StringBuilder 512
            [void][FlexLabels]::GetWindowText([IntPtr]$c.NativeWindowHandle,$text,512)
            if ($text.Length) { $label = $text.ToString() } else { $label = $c.Name }
        }
        if ($CaptureNavigation -and $rect.Left -eq 0 -and $rect.Width -eq 253 -and $rect.Height -gt 600 -and $c.NativeWindowHandle) {
            Add-Type -AssemblyName System.Drawing
            $image = New-Object Drawing.Bitmap ([int]$rect.Width),([int]$rect.Height)
            $graphics = [Drawing.Graphics]::FromImage($image)
            $dc = $graphics.GetHdc()
            try { $ok = [FlexLabels]::PrintWindow([IntPtr]$c.NativeWindowHandle,$dc,1) }
            finally { $graphics.ReleaseHdc($dc); $graphics.Dispose() }
            if ($ok) { $image.Save(($OutputPath+'.png'),[Drawing.Imaging.ImageFormat]::Png) }
            $image.Dispose()
        }
        $items = @(if ($c.ClassName -match 'WindowsForms10.Window' -and $c.NativeWindowHandle) {
            $client = [FlexLabels]::Client([IntPtr]$c.NativeWindowHandle)
            if ($client) { Read-Items $client '' 0 }
        })
        [ordered]@{
            items = $items
            window = $window.Current.Name
            rect = $rect.ToString()
            type = $type
            id = $c.AutomationId
            label = $label
            class = $c.ClassName
            enabled = $c.IsEnabled
            offscreen = $c.IsOffscreen
            patterns = @($element.GetSupportedPatterns() | ForEach-Object ProgrammaticName)
        }
    }
})
[ordered]@{
    desktopAvailable = $accessible
    foreground = [FlexLabels]::GetForegroundWindow().ToInt64()
    observed = (Get-Date).ToString('o')
    version = $flex[0].FileVersion
    windows = $windows.Count
    elevated = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    menus = @(Read-Menu ([FlexLabels]::GetMenu($flex[0].MainWindowHandle)) '')
    controls = $controls
} | ConvertTo-Json -Depth 5 | Out-File -Encoding utf8 -NoClobber -FilePath $OutputPath
