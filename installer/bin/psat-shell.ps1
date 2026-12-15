# psat-shell.ps1 - a PowerShell window with the psat commands (Start menu: "psat PowerShell"; installed by psat-setup)
$bin = Split-Path -Parent $MyInvocation.MyCommand.Path
$env:Path = "$bin;" + $env:Path
Set-Location $HOME
$host.UI.RawUI.WindowTitle = "psat"
Write-Host "psat (psa-translator)" -ForegroundColor Cyan
& "$bin\psat.cmd" --version
Write-Host ""
Write-Host "  psat session                the session window: the bridge, the request, the go-ahead, STOP"
Write-Host "  psat bridge start | stop    the session window opened in this account's desktop (also over SSH) | the task removed"
Write-Host "  psat bridge at-logon        the session window at each log-in of this account"
Write-Host "  psat bridge status | ping   is it running, which version | one round trip through it"
Write-Host "  psat instrument             the PSA now (read only)"
Write-Host "  psat connect                the Claude app's entry for another computer (psat-mcp over SSH)"
Write-Host "  psat format                 the study format"
Write-Host "  psat run FILE / study-status ID / cancel ID"
Write-Host "  psat --help                 every command"
Write-Host ""
Write-Host "Guides: $bin\..\docs   Examples: $bin\..\examples   Connect from another computer: $bin\..\connect.txt"
Write-Host "Your profile: $HOME\psat   Results: $HOME\psat_runs"
Write-Host ""
