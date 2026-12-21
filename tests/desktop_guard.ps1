# Parse the pilot but execute only its decision function against a fake link provider.
param([string]$Source = (Join-Path $PSScriptRoot '..\tools\flex_desktop.ps1'))
$ErrorActionPreference = 'Stop'
$tokens = $errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($Source,[ref]$tokens,[ref]$errors)
if ($errors.Count) { throw $errors[0] }
$guard = $ast.Find({param($node)
    $node -is [Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -eq 'Remote-Link'
},$true)
if (!$guard) { throw 'Missing remote guard.' }
. ([scriptblock]::Create($guard.Extent.Text))
function Find-Link($snapshot,$topic,$pattern) {
    if ($topic -ne 'Tools') { throw 'Wrong scope' }
    foreach ($name in $snapshot.links) {
        if ($name -cmatch $pattern) { [pscustomobject]@{name=$name} }
    }
}
function Check-State($names,$count,$blocked,$expected) {
    $fixture = @{links=$names; state=@{activeLabels=$count; sopOpen=$blocked; mainEnabled=!$blocked}}
    try { $null = Remote-Link $fixture }
    catch {
        if ($null -ne $expected -or $_.Exception.Message -notmatch 'Dialog blocks|Missing or ambiguous|indicators disagree') { throw }
        return
    }
    if ($null -eq $expected -or $fixture.state.remoteActive -ne $expected) { throw 'Incorrect remote state decision' }
}
$on = 'Disable Remote Control'
$off = 'Enable Remote Control'
Check-State $on 1 $false $true
Check-State $off 0 $false $false
Check-State $off 1 $false $null
Check-State $on 0 $false $null
Check-State $on 2 $false $null
Check-State $on 1 $true $null
Check-State @($on,$off) 1 $false $null
Check-State @() 0 $false $null
Check-State 'Remote Schedule Setup' 0 $false $null
