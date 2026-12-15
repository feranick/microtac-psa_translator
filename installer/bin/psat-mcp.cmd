@echo off
rem psat-mcp - the MCP server (stdio; installed by psat-setup)
"%~dp0..\python\python.exe" -m psa_translator.mcp_server %*
