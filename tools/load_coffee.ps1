# W2 operator-approved pilot. Select the exact COFFEE entry in the load-only combo.
param([Parameter(Mandatory)][string]$OutputPath,
      [Parameter(Mandatory)][ValidateSet('Request','Confirm')][string]$Step)
$ErrorActionPreference='Stop'
trap { $_ | Out-String | Out-File ($OutputPath+'.err'); exit 1 }
. (Join-Path $PSScriptRoot 'sop_options.ps1') -OutputPath $OutputPath -DefinitionsOnly
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class CoffeeLoad {
    [DllImport("user32.dll")] static extern int GetDlgCtrlID(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr GetParent(IntPtr h);
    [DllImport("user32.dll")] static extern IntPtr SendMessageTimeout(IntPtr h,uint m,IntPtr w,IntPtr l,uint f,uint ms,out IntPtr n);
    [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h,uint m,IntPtr w,IntPtr l);
    public static void Request(IntPtr combo,int index) {
        var parent=GetParent(combo);
        int id=GetDlgCtrlID(combo)&65535;
        IntPtr n;
        if(parent==IntPtr.Zero || SendMessageTimeout(combo,334,(IntPtr)index,IntPtr.Zero,2,1000,out n)==IntPtr.Zero || n.ToInt32()!=index)
            throw new Exception("Selection not verified");
        foreach(int code in new int[]{1,9}) {
            if(!PostMessage(parent,273,(IntPtr)(id|(code<<16)),combo)) throw new Exception("Notification failed");
        }
    }
}
'@
$dialog=Current-Dialog
$title=[OptionsUI]::Text($dialog)
if ($Step -eq 'Request') {
    if ($title -cne 'Measurement SOP') { throw 'Expected Measurement SOP' }
    $rows=@(Read-Controls $dialog)
    $labels=@($rows|Where-Object kind -eq 'STATIC')
    if ($labels.text -cnotcontains 'CAFFE' -or $labels.text -cnotcontains 'YES') { throw 'Recheck baseline' }
    $load=@($labels|Where-Object text -ceq 'Select Saved SOP')
    $save=@($labels|Where-Object text -ceq 'SOP Name to Save or Delete')
    if ($load.Count -ne 1 -or $save.Count -ne 1) { throw 'Unknown layout' }
    $boxes=@($rows|Where-Object { $_.kind -eq 'COMBOBOX' -and $_.enabled -and
        $_.parent -eq $load[0].parent -and $_.y -gt $load[0].y -and $_.y -lt $save[0].y })
    if ($boxes.Count -ne 1) { throw 'Ambiguous load combo' }
    $choices=$boxes[0].choices
    $index=[array]::IndexOf($choices,'COFFEE')
    if ($index -lt 0 -or @($choices -ceq 'COFFEE').Count -ne 1 -or (Current-Dialog) -ne $dialog) { throw 'Expected exact COFFEE' }
    [CoffeeLoad]::Request([IntPtr]$boxes[0].handle,$index)
    Start-Sleep 2
}
if ($Step -eq 'Confirm') {
    $rows=@(Read-Controls $dialog)
    $yes=@($rows|Where-Object { $_.kind -ceq 'Button' -and $_.text -ceq '&Yes' -and $_.enabled })
    if ($title -cne 'Measurement SOP' -or $yes.Count -ne 1 -or $rows.text -cnotcontains 'Do you want to load this SOP?' -or
        $rows.text -cnotcontains '&No') { throw 'Unexpected prompt' }
    $parent=[OptionsUI]::GetParent($dialog)
    if ([OptionsUI]::Text($parent) -cne 'Measurement SOP') { throw 'Unexpected owner' }
    $fields=@(Read-Controls $parent)
    $boxes=@($fields|Where-Object { $_.kind -eq 'COMBOBOX' -and $_.y -eq 198 })
    if ($boxes.Count -ne 1 -or $boxes[0].text -cne 'COFFEE' -or $boxes[0].index -lt 0 -or
        $boxes[0].choices[$boxes[0].index] -cne 'COFFEE' -or (Current-Dialog) -ne $dialog) { throw 'Unverified selection' }
    if (![OptionsUI]::PostMessage([IntPtr]$yes[0].handle,245,[IntPtr]::Zero,[IntPtr]::Zero)) { throw 'Confirm failed' }
    Start-Sleep 2
}
$h=Current-Dialog
[ordered]@{time=(Get-Date).ToString('o'); title=[OptionsUI]::Text($h); step=$Step
    controls=@(Read-Controls $h|Select-Object kind,text,enabled)} |
    ConvertTo-Json -Depth 4 | Out-File -Encoding utf8 -NoClobber $OutputPath
