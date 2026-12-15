@echo off
rem psat - the psa-translator command line (installed by psat-setup)
"%~dp0..\python\python.exe" -m psa_translator.cli %*
