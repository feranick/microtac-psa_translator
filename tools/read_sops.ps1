# Read the visible chooser in the FLEX desktop. No menu actions or selections.
param([switch]$IncludeCurrent)
& (Join-Path $PSScriptRoot '..\psa_translator\read_sops.ps1') -IncludeCurrent:$IncludeCurrent
