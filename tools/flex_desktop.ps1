# Commissioning only. Runs in the FLEX desktop with inventory_flex.ps1 alongside.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Inspect','CloseSop','OpenSop','Tools','Measurement','Application','TurboPanel','RemoteOn','RemoteOff')][string]$Action,
    [Parameter(Mandatory)][string]$OutputPath, [string]$ReferencePane
)
$ErrorActionPreference = 'Stop'
trap { $_ | Out-String | Out-File ($OutputPath+'.err'); exit 1 }
if (Test-Path $OutputPath) { throw 'Use a new evidence path.' }
$reader = Join-Path $PSScriptRoot 'inventory_flex.ps1'
. $reader -OutputPath $OutputPath -Library
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Drawing @'
using System;
using System.Runtime.InteropServices;
public static class FlexDialog {
    [DllImport("user32.dll")]
    public static extern IntPtr WindowFromPoint(System.Drawing.Point p);
    [DllImport("user32.dll")]
    public static extern bool PostMessage(IntPtr hwnd, uint msg, IntPtr w, IntPtr l);
    [DllImport("user32.dll")]
    public static extern bool IsChild(IntPtr parent, IntPtr child);
}
'@
function Caption($h) {
    $buf = New-Object Text.StringBuilder 512
    [void][FlexLabels]::GetWindowText($h,$buf,512)
    $buf.ToString()
}
function Read-State {
    $session = (Get-Process -Id $PID).SessionId
    $app = @(Get-Process FLEXUserInterface | Where-Object SessionId -eq $session)
    if ($app.Count -ne 1 -or !$session -or $app[0].FileVersion -ne '12.2.0.0') { throw 'Check FLEX instance and version.' }
    $filter = New-Object System.Windows.Automation.PropertyCondition(
        [System.Windows.Automation.AutomationElement]::ProcessIdProperty, $app[0].Id)
    $scope = [System.Windows.Automation.TreeScope]
    $wins = [System.Windows.Automation.AutomationElement]::RootElement.FindAll($scope::Children, $filter)
    if ($wins.Count -ne 1) { throw 'Unexpected FLEX windows.' }
    $root = $wins[0]
    $controls = @(foreach ($el in $root.FindAll($scope::Subtree,$filter)) {
        $c = $el.Current
        if ($c.IsOffscreen -or !$c.NativeWindowHandle) { continue }
        $h = [IntPtr]$c.NativeWindowHandle
        [pscustomobject]@{h=$h; label=Caption $h; enabled=$c.IsEnabled; class=$c.ClassName; rect=$c.BoundingRectangle}
    })
    $dialogs = @($controls | Where-Object label -eq 'Measurement SOP' | Where-Object class -match 'WindowsForms10.Window')
    $main = [IntPtr]$root.Current.NativeWindowHandle
    if ($controls.label -notcontains 'Sync  Analyzer' -or
        !(@($controls | Where-Object label -like '2R: DRY TURBO -*').Count)) { throw 'Expected the Sync dry display.' }
    if ((Caption $main) -notlike 'FLEX 12.2.0 -*' -or $dialogs.Count -gt 1) { throw 'Unexpected screen.' }
    $dialog = if ($dialogs.Count) { $dialogs[0].h } else { [IntPtr]::Zero }
    $expected = if ($dialog.ToInt64()) { $dialog } else { $main }
    $foreground = [FlexLabels]::GetForegroundWindow()
    $active = @($controls | Where-Object label -eq 'Remote Control Active').Count
    $state = [ordered]@{
        time=(Get-Date).ToString('o'); pid=$app[0].Id; foreground=($foreground -eq $expected)
        mainEnabled=$root.Current.IsEnabled; sopOpen=($dialogs.Count -eq 1)
        activeLabels=$active; noSetzero=($controls.label -contains 'No Setzero')
    }
    if ($dialog.ToInt64()) {
        $inside = @($controls | Where-Object { [FlexDialog]::IsChild($dialog,$_.h) })
        foreach ($key in 'Base SOP:','User Modified:') {
            $row = @($inside | Where-Object label -eq $key)
            if ($row.Count -ne 1) { throw 'SOP field unavailable.' }
            $values = @($inside | Where-Object {
                $_.class -match 'STATIC' -and $_.rect.Left -gt $row[0].rect.Left -and
                [Math]::Abs($_.rect.Top - $row[0].rect.Top) -lt 5 -and $_.label.Trim()
            })
            if ($values.Count -ne 1) { throw 'Ambiguous SOP field.' }
            $state[$key] = $values[0].label
        }
    }
    [pscustomobject]@{state=$state; controls=$controls; inside=$inside; main=$main; dialog=$dialog}
}
$before = Read-State
$b = $before.state
function Find-Link($snapshot, $topic, $pattern) {
    foreach ($control in $snapshot.controls) {
        if (!$control.enabled -or $control.class -notmatch 'WindowsForms10.Window' -or
            $control.rect.Left -lt 0 -or $control.rect.Left -gt 10 -or $control.rect.Width -gt 253) { continue }
        $client = [FlexLabels]::Client($control.h)
        for ($i=1;$i -le $client.accChildCount;$i++) {
            try { $page = $client.accChild($i) } catch { continue }
            if (!$page -or $page.accName(0) -cne $topic -or $page.accRole(0) -ne 37) { continue }
            for ($j=1;$j -le $page.accChildCount;$j++) {
                $link = $page.accChild($j)
                if ($link.accName(0) -cmatch $pattern -and $link.accRole(0) -eq 30 -and
                    $link.accDefaultAction(0) -eq 'Click' -and $link.accState(0) -eq 0) {
                    [pscustomobject]@{target=$link; name=$link.accName(0)}
                }
            }
        }
    }
}
function Remote-Link($snapshot) {
    if ($snapshot.state.sopOpen -or !$snapshot.state.mainEnabled) { throw 'Dialog blocks Tools.' }
    $links = @(Find-Link $snapshot 'Tools' '^(Enable|Disable) Remote Control$')
    if ($links.Count -ne 1) { throw 'Missing or ambiguous Tools remote link.' }
    $on = $links[0].name -ceq 'Disable Remote Control'
    if ($snapshot.state.activeLabels -ne [int]$on) { throw 'Remote indicators disagree.' }
    $snapshot.state.remoteLink = $links[0].name
    $snapshot.state.remoteActive = $on
    $links[0]
}
$b | ConvertTo-Json | Out-File ($OutputPath+'.before') -NoClobber
$remote = $Action -in 'RemoteOn','RemoteOff'
if ($Action -ne 'Inspect' -and (!$b.foreground -or !$b.noSetzero -or (!$remote -and $b.activeLabels -ne 1))) {
    throw 'Require foreground idle baseline.'
}
$sent = $false
$nav = @{Tools=762; Measurement=698; Application=666; TurboPanel=730}
if ($nav.ContainsKey($Action)) {
    if (!$b.mainEnabled -or $b.sopOpen -or !$ReferencePane) { throw 'Require unblocked main window and reviewed pane.' }
    $panes = @($before.controls | Where-Object {
        $_.rect.Left -eq 0 -and $_.rect.Width -eq 253 -and $_.rect.Height -in 804,805 -and $_.enabled
    })
    if ($panes.Count -ne 1) { throw 'Unrecognized navigation panel.' }
    $pane = $panes[0]
    $height = [int]$pane.rect.Height
    $shift = $height - 805
    $y = $nav[$Action] + $shift
    # Approved captures of the 253 x 805 panel. Only the unselected target strip is compared.
    $trusted = if ($Action -eq 'Measurement') {
        '8EB55BB892AA13BFD52D3FB307C31DB7967E913B64A5457BF7B1648D1BC44467'
    } else {
        '5D01DF3CBDBFBD74E0D3825189496F5EA62F31C18920601F911D9726E895AFB0'
    }
    if ((Get-FileHash -LiteralPath $ReferencePane).Hash -ne $trusted) { throw 'Unreviewed pane reference.' }
    $ref = [Drawing.Bitmap]::FromFile($ReferencePane)
    $live = New-Object Drawing.Bitmap 253,$height
    $g = [Drawing.Graphics]::FromImage($live)
    $dc = $g.GetHdc()
    try { $ok = [FlexLabels]::PrintWindow($pane.h,$dc,1) }
    finally { $g.ReleaseHdc($dc); $g.Dispose() }
    try {
        if (!$ok -or $ref.Width -ne 253 -or $ref.Height -ne 805) { throw 'Invalid pane capture.' }
        for ($r=$y-7; $r -le $y+7; $r++) {
            for ($x=9; $x -lt 180; $x++) {
                if ($live.GetPixel($x,$r).ToArgb() -ne $ref.GetPixel($x,($r-$shift)).ToArgb()) { throw 'Navigation label changed.' }
            }
        }
    } finally { $ref.Dispose(); $live.Dispose() }
    $point = New-Object Drawing.Point 55,([int]$pane.rect.Top+$y)
    if ([FlexDialog]::WindowFromPoint($point) -ne $pane.h -or [FlexLabels]::GetForegroundWindow() -ne $before.main) {
        throw 'Navigation target blocked.'
    }
    $pos = [IntPtr](55 + 65536*$y)
    foreach ($msg in 512,513,514) {
        if (![FlexDialog]::PostMessage($pane.h,$msg,[IntPtr][int]($msg -eq 513),$pos)) { throw 'Navigation message failed.' }
    }
    $sent = $true
}
if ($Action -eq 'CloseSop' -and $b.sopOpen) {
    $close = @($before.inside | Where-Object { $_.label -ceq 'Close' -and $_.enabled -and $_.class -match 'BUTTON' })
    if ($close.Count -ne 1 -or $b.mainEnabled -or [FlexLabels]::GetForegroundWindow() -ne $before.dialog) { throw 'Expected exactly one dialog Close.' }
    $sent = [FlexDialog]::PostMessage($close[0].h,0x00F5,[IntPtr]::Zero,[IntPtr]::Zero)
    if (!$sent) { throw 'Close request failed.' }
}
if ($Action -eq 'OpenSop' -and !$b.sopOpen) {
    if (!$b.mainEnabled) { throw 'Main window blocked.' }
    $links = @(Find-Link $before 'SOP' '^Measurement SOP$')
    if ($links.Count -ne 1 -or $links[0].target.accName(0) -cne 'Measurement SOP' -or
        [FlexLabels]::GetForegroundWindow() -ne $before.main) { throw "Measurement SOP links=$($links.Count), foreground=$([FlexLabels]::GetForegroundWindow() -eq $before.main)" }
    $links[0].target.accDoDefaultAction(0)
    $sent = $true
}
if ($remote) {
    $wanted = $Action -eq 'RemoteOn'
    $target = Remote-Link $before
    if ($b.remoteActive -ne $wanted) {
        if ([FlexLabels]::GetForegroundWindow() -ne $before.main -or
            $target.target.accName(0) -cne $target.name) { throw 'Target changed.' }
        $target.target.accDoDefaultAction(0)
        $sent = $true
    }
}
if ($sent) { Start-Sleep -Seconds 2 }
$result = Read-State
$after = $result.state
$ok = $after.foreground -and $after.noSetzero -and ($after.mainEnabled -ne $after.sopOpen) -and
    $after.pid -eq $b.pid -and $after.activeLabels -eq $b.activeLabels -and
    ($Action -eq 'Inspect' -or $after.sopOpen -eq ($Action -eq 'OpenSop'))
$items = @(if ($nav.ContainsKey($Action)) {
    foreach ($control in $result.controls) {
        if ($control.rect.Left -ge 0 -and $control.rect.Left -lt 10 -and $control.rect.Width -le 253 -and $control.class -match 'WindowsForms10.Window') {
            Read-Items ([FlexLabels]::Client($control.h)) '' 0
        }
    }
    $marker = @{
        Tools='Disable Remote Control'
        Measurement='Measurement SOP'
        Application='Open Database for Recall'
        TurboPanel='Dry Feeder HOME'
    }[$Action]
})
if ($nav.ContainsKey($Action)) {
    $ok = $ok -and $items.name -contains $marker
}
if ($remote) {
    $null = Remote-Link $result
    $ok = $after.pid -eq $b.pid -and $after.foreground -and $after.noSetzero -and $after.remoteActive -eq $wanted
}
[ordered]@{items=$items; action=$Action; sent=$sent; before=$b; after=$after; verified=$ok} |
    ConvertTo-Json -Depth 5 | Out-File $OutputPath -NoClobber
if (!$ok) { exit 2 }
