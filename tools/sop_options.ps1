# FLEX 12.2.0.0 commissioning only. Keep snapshots on the operator PC.
param([Parameter(Mandatory)][string]$OutputPath,
      [ValidateSet('Inspect','Open','Cancel','Survey')][string]$Action='Inspect',
      [ValidateSet('CAFFE','COFFEE')][string]$Base='CAFFE',
      [ValidateSet('YES','NO')][string]$Modified='YES',
      [switch]$DefinitionsOnly)
$ErrorActionPreference='Stop'
trap { $_ | Out-String | Out-File ($OutputPath+'.err'); exit 1 }
if (Test-Path $OutputPath) { throw 'New evidence path required' }
. (Join-Path $PSScriptRoot 'inventory_flex.ps1') -OutputPath $OutputPath -Library
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Runtime.InteropServices;
using System.Collections.Generic;
using System.Text;
public static class OptionsUI {
    delegate bool EnumCallback(IntPtr h, IntPtr p);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr h, EnumCallback cb, IntPtr p);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] public static extern bool IsWindowEnabled(IntPtr h);
    [DllImport("user32.dll")] public static extern IntPtr GetParent(IntPtr h);
    [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out Rect r);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h,StringBuilder b,int n);
    [DllImport("user32.dll",CharSet=CharSet.Unicode)] static extern IntPtr SendMessageTimeout(IntPtr h,uint msg,IntPtr w,StringBuilder b,uint flags,uint ms,out IntPtr result);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h,uint msg,IntPtr w,IntPtr l);
    public struct Rect {public int x,y,right,bottom;}
    public static Rect Bounds(IntPtr h) { Rect r; if(!GetWindowRect(h,out r)) throw new Exception("Missing rectangle"); return r; }
    public static string Class(IntPtr h) {var b=new StringBuilder(256); GetClassName(h,b,256);return b.ToString().Split(new[]{".app."},StringSplitOptions.None)[0].Replace("WindowsForms10.","");}
    public static string Text(IntPtr h) {
        var b=new StringBuilder(32768);
        IntPtr n;
        if(SendMessageTimeout(h,13,(IntPtr)b.Capacity,b,2,500,out n)==IntPtr.Zero || n.ToInt32()==b.Capacity-1) throw new Exception("Unreadable or truncated text");
        return b.ToString();
    }
    public static string[] Choices(IntPtr h) {
        int count=Query(h,326);
        if(count<0 || count>500) throw new Exception("Unknown combo size");
        string[] options=new string[count];
        for(int i=0;i<count;i++) {
            var b=new StringBuilder(32768);
            IntPtr n;
            if(SendMessageTimeout(h,329,(IntPtr)i,null,2,500,out n)==IntPtr.Zero || n.ToInt32()<0 || n.ToInt32()>=b.Capacity ||
               SendMessageTimeout(h,328,(IntPtr)i,b,2,500,out n)==IntPtr.Zero || n.ToInt32()<0)
                throw new Exception("Cannot read combo entry");
            options[i]=b.ToString();
        }
        return options;
    }
    public static int Query(IntPtr h,uint msg) {
        IntPtr n;
        if(SendMessageTimeout(h,msg,IntPtr.Zero,null,2,500,out n)==IntPtr.Zero) throw new Exception("Read timed out");
        return n.ToInt32();
    }
    public static IntPtr[] Children(IntPtr h) {
        var a=new List<IntPtr>();
        EnumChildWindows(h, delegate(IntPtr c,IntPtr p){ if(IsWindowVisible(c)) a.Add(c);return true; },IntPtr.Zero);
        return a.ToArray();
    }
}
'@
$session=(Get-Process -Id $PID).SessionId
$app=@(Get-Process FLEXUserInterface | Where-Object SessionId -eq $session)
if (!$session -or $app.Count -ne 1 -or $app[0].FileVersion -ne '12.2.0.0') { throw 'Expected one commissioned FLEX instance' }
function Current-Dialog {
    $h=[FlexLabels]::GetForegroundWindow()
    [uint32]$owner=0
    [void][OptionsUI]::GetWindowThreadProcessId($h,[ref]$owner)
    if ($owner -ne $app[0].Id -or ![OptionsUI]::IsWindowEnabled($h)) { throw 'FLEX not foreground' }
    $h
}
function Read-Controls($h) {
    $bounds=[OptionsUI]::Bounds($h)
    foreach ($child in [OptionsUI]::Children($h)) {
        $c=[OptionsUI]::Class($child)
        $r=[OptionsUI]::Bounds($child)
        $data=[ordered]@{handle=$child.ToInt64();parent=[OptionsUI]::GetParent($child).ToInt64()
            kind=$c; x=($r.x-$bounds.x); y=($r.y-$bounds.y); enabled=[OptionsUI]::IsWindowEnabled($child)
            text=[OptionsUI]::Text($child)}
        if ($c -eq 'BUTTON') { $data.check=[OptionsUI]::Query($child,240) }
        if ($c -eq 'COMBOBOX') { $data.index=[OptionsUI]::Query($child,327); $data.choices=[OptionsUI]::Choices($child) }
        if ($c -eq 'LISTBOX') { $data.count=[OptionsUI]::Query($child,395) }
        if ($c -eq 'SysTabControl32') {
            $data.count=[OptionsUI]::Query($child,4868)
            $data.index=[OptionsUI]::Query($child,4875)
            $client=[FlexLabels]::Client($child)
            $data.pages=@(for($i=1;$i -le $data.count;$i++){
                try { $item=$client.accChild($i); if($item){$item.accName(0)}else{$client.accName($i)} }
                catch { '<unavailable>' }
            })
        }
        [pscustomobject]$data
    }
}
if ($DefinitionsOnly) { return }
$dialog=Current-Dialog
$title=[OptionsUI]::Text($dialog)
if ($Action -in 'Open','Cancel') {
    $open=$Action -eq 'Open'
    $expected=if($open){'Measurement SOP'}else{'SOP Options'}
    $label=if($open){'Options'}else{'Cancel'}
    if ($title -cne $expected) { throw "Unexpected dialog $title" }
    $fields=@(Read-Controls $dialog)
    if ($open) {
        $labels=@($fields|Where-Object kind -eq 'STATIC')
        if ($labels.text -cnotcontains $Base -or $labels.text -cnotcontains $Modified) { throw 'SOP baseline changed' }
    }
    $buttons=@($fields|Where-Object {$_.enabled -and $_.kind -eq 'BUTTON' -and $_.text -ceq $label})
    if ($buttons.Count -ne 1 -or (Current-Dialog) -ne $dialog) { throw "Missing or ambiguous $label" }
    if (![OptionsUI]::PostMessage([IntPtr]$buttons[0].handle,245,[IntPtr]::Zero,[IntPtr]::Zero)) { throw 'Dialog request failed' }
    Start-Sleep 2
    $dialog=Current-Dialog
    $title=[OptionsUI]::Text($dialog)
}
if ($Action -eq 'Cancel' -and $title -like 'FLEX 12.2.0 -*') {
    [ordered]@{title='FLEX main'; time=(Get-Date).ToString('o'); action=$Action} |
        ConvertTo-Json | Out-File -Encoding utf8 -NoClobber $OutputPath
    return
}
if ($Action -eq 'Open' -and $title -cne 'SOP Options') { throw 'Opening Options unverified' }
if ($Action -eq 'Cancel' -and $title -cne 'Measurement SOP') { throw 'Cancel unverified' }
if ($title -notin 'Measurement SOP','SOP Options') { throw "Review unexpected window $title" }
function Cells($client,[int]$level) {
    if (!$client -or $level -ge 4) { return }
    for ($n=1;$n -le [Math]::Min(30,[int]$client.accChildCount);$n++) {
        try {
            $item=$client.accChild($n)
            if ($item) {
                [ordered]@{role=$item.accRole(0); name=$item.accName(0); value=$item.accValue(0)}
                Cells $item ($level+1)
            } else {
                [ordered]@{role=$client.accRole($n); name=$client.accName($n); value=$client.accValue($n)}
            }
        } catch { continue }
    }
}
function Save-Page($path) {
    if ((Current-Dialog) -ne $dialog) { throw 'Dialog changed' }
    $r=[OptionsUI]::Bounds($dialog)
    $img=New-Object Drawing.Bitmap ($r.right-$r.x),($r.bottom-$r.y)
    $g=[Drawing.Graphics]::FromImage($img)
    $dc=$g.GetHdc()
    try { $ok=[FlexLabels]::PrintWindow($dialog,$dc,0) }
    finally { $g.ReleaseHdc($dc); $g.Dispose() }
    if ($ok) { $img.Save(($path+'.png'),[Drawing.Imaging.ImageFormat]::Png) }
    $img.Dispose()
    $controls=@(Read-Controls $dialog)
    if ($controls.text -contains 'Perspective') {
        foreach ($grid in $controls | Where-Object { $_.kind -eq 'Window.8' -and $_.y -eq 112 }) {
            $grid | Add-Member -NotePropertyName cells -NotePropertyValue @(Cells ([FlexLabels]::Client([IntPtr]$grid.handle)) 0)
        }
    }
    if ((Current-Dialog) -ne $dialog) { throw 'Dialog changed during read' }
    [ordered]@{title=$title; time=(Get-Date).ToString('o'); action=$Action; controls=$controls} |
        ConvertTo-Json -Depth 6 | Out-File -Encoding utf8 -NoClobber $path
}
function Tabs {
    Read-Controls $dialog | Where-Object kind -eq 'SysTabControl32' | Sort-Object y
}
function Show-Page($tab,[int]$index) {
    $h=[IntPtr]$tab.handle
    $child=$index+1
    $client=[FlexLabels]::Client($h)
    if (!$tab.enabled -or $index -lt 0 -or $index -ge $tab.count -or
        $client.accName($child) -cne $tab.pages[$index] -or $client.accRole($child) -ne 37 -or
        $client.accDefaultAction($child) -cne 'Switch' -or (Current-Dialog) -ne $dialog) {
        throw 'Expected named tab switch'
    }
    if ([OptionsUI]::Query($h,4875) -ne $index) {
        $client.accDoDefaultAction($child)
        Start-Sleep -Milliseconds 400
    }
    if ((Current-Dialog) -ne $dialog -or [OptionsUI]::Query($h,4875) -ne $index) {
        throw "Page not verified: $($tab.pages[$index])"
    }
}
if ($Action -eq 'Survey') {
    if ($title -cne 'SOP Options') { throw 'Expected SOP Options' }
    $root=@(Tabs)[0]
    if (($root.pages -join '|') -cne 'Identifiers|Timing|Analysis|Perspective|TurboSync|Auxiliary') { throw 'Unexpected pages' }
    $pages=@(for($i=0;$i -lt $root.count;$i++){
        Show-Page $root $i
        $tabs=@(Tabs)
        if ($tabs.Count -gt 2 -or $tabs[0].handle -ne $root.handle) { throw 'Unexpected nested tabs' }
        if ($tabs.Count -eq 1) {
            Save-Page "$OutputPath.$i"
            $root.pages[$i]
        } else {
            $nested=$tabs[1]
            for($j=0;$j -lt $nested.count;$j++) {
                Show-Page $nested $j
                Save-Page "$OutputPath.$i-$j"
                $root.pages[$i]+'/'+$nested.pages[$j]
            }
            Show-Page $nested $nested.index
        }
    })
    Show-Page $root $root.index
    $pages | ConvertTo-Json | Out-File -Encoding utf8 -NoClobber $OutputPath
} else { Save-Page $OutputPath }
