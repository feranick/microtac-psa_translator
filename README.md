# psat: the PSA for LLM-based tools

psat reads archived FLEX databases, Microtrac Sync exports, saved SOP names and the current FLEX 12.2.0 display.
The CLI and MCP server share read-only workflows for admins and single mode. The two live
reads are under commissioning. Agents cannot send arbitrary commands, change SOPs,
start measurements or stop the analyzer.

**Resuming commissioning?** Start with the [remote checklist](TESTING.md#resume-here) and [archive findings](docs/commissioning.md#archive-audit).

## Search historical samples

Use `database_search` to search across local MDB copies by sample identifiers,
title, SOP, material, carrier, filename or acquisition dates. Use `database_result`
with the returned database, run_data_id and sha256 for peaks, percentiles,
measurement settings and optional channels. Read the [setup and mapping notes](docs/mdb.md)
before interpreting reconstructed channels. Try `PSAT_MODE=sim psat run examples/database.json --wait 40`.

## Recover a DAT export

Use `dat_search` and `dat_result` for [dry Sync DAT files](docs/dat.md) in
`PSAT_EXPORT_DIR`. Search returns file snapshots. Retrieval also works when
the original database is unavailable. Both MDB and DAT details support
`detectors: true` for raw set-zero and run arrays.

## Compare particle size distributions

Use [calculated perspectives](docs/perspectives.md) on the same DAT or MDB result.
Set `perspective` to `volume`, `area` or `number` and `channels` to true.
The plot and table use the requested basis. Calculated percentiles are estimates.
Read [estimated peaks](docs/perspectives.md#peak-separation) under `projection.estimated_peaks`. The stored summary and peaks keep their original meaning.

## Read a result

1. Call `study_format`, then `instrument`. Check the mode and export availability.
   In simulation the bundled example has altered identifiers. In instrument mode use a
   reviewed profile and the configured export folder (default
   `C:\Microtrac\FLEX 12.2.0\ExportData`, override with `PSAT_EXPORT_DIR`).
   The folder includes multiple users' data, so these studies are for single mode and admins.
2. Validate and run `{"summary":{"kind":"last_result"}}` with `validate_studies` and
   `run_studies`. Poll `study_status` if necessary. Check the study's `complete` flag.
   Latest means greatest timestamp in the export filename. Report acquisition time, record,
   source and units. Treat sample IDs as labels. The CSV cannot verify the SOP or readiness.
3. For all rows use `{"detail":{"kind":"result","source":"MTData_16_12_2026_12_41_15.csv","channels":true}}`,
   substituting the exact returned basename. Compare SHA-256 on both responses before combining.
   The reader supports the observed 50-channel, three-column layout. It preserves summary labels,
   returns percentiles in µm and reports peak width as exported. Loading factor, transmission
   and RMS were in a separate HTML report and are outside this reader.

From a development checkout, run `PSAT_MODE=sim psat run examples/results.json --wait 10`
in a POSIX shell. On PowerShell set `$env:PSAT_MODE = 'sim'` first, then run
`psat run examples/results.json --wait 10`. The old `wait` and `move` examples only exercise the simulator.

## Search saved SOPs

Use `{"lookup":{"kind":"list_sops","match":"coffee"}}` or omit `match` for all names.
The agent reads a saved chooser snapshot and reports the file modification time. A name
in the list gives no information about the active SOP. Only admins and single mode have access.
The simulator contains three examples.

To refresh a snapshot, run [read_sops.ps1](tools/read_sops.ps1) from the checkout in
the FLEX desktop while Select Saved SOP is visible. The script reads the two combo boxes
without selecting an item. Use a new filename for each capture and keep it outside the repo.

```powershell
$capture = .\tools\read_sops.ps1
if ($capture) {
    $file = Join-Path $env:TEMP ("flex-sops-" + [guid]::NewGuid() + ".json")
    $capture | Out-File -Encoding utf8 -NoClobber -FilePath $file
    $env:PSAT_SOP_SNAPSHOT = $file
}
```

Start the CLI or MCP server with that environment. The default location is
`PSAT_HOME/flex-sop-combos.json`. The reader checks the two lists agree after removing
the blank and LAST USED entries. Two fresh reads agreed on 27 saved SOPs at commissioning.

## Read the current FLEX screen

Use separate requests. Check the actual desktop state first. The `instrument` tool reports
configuration and cannot establish analyzer readiness or detect open dialogs.

| Request | Required state | What to report |
|---|---|---|
| `{"sop":{"kind":"current_sop"}}` | Instrument-mode psat session running in the FLEX desktop, Measurement SOP open with the chooser visible | Report `base_sop`, `user_modified` and `observed_at` together. YES means active settings may differ from the saved SOP. If unavailable, report unknown. |
| `{"screen":{"kind":"display_result","channels":true}}` | Idle live Sync display, Remote Control Active, no dialogs or other client, unchanged display layout | Report the read interval, loading factor, summary and percentiles in µm, peaks and optional 50 channels. The display supplies no record ID. Zero-filled Size Percent slots can be blank. |

The display workflow is disabled by default. An administrator must verify the dedicated
SerialLoom endpoint and set `display.port` and `display.serial` in the machine profile.
Instrument mode requires a reviewed profile. The workflow checks endpoint identity, pings
FLEX and queries 701–708 in order even when channels are omitted from the response.
Keep the display steady throughout. On local control or any error, stop and check FLEX.
Use a timestamped export for an identified result. See [the test plan](TESTING.md).

## Install (development)

```
python installer/labt.py install
pip install -e ".[mcp,test]"
pytest -q tests                     # on the simulated instrument
```

## Use

| | |
|---|---|
| the instrument PC | `psat-setup-<version>.exe` from the releases (https://github.com/feranick/microtac-psa_translator/releases): `INSTALL.md` |
| a chat on the instrument PC or over SSH | `psat-mcp` (stdio); `psat connect` gives the Claude app's entry for another computer |
| the session window at the PC (the bridge to FLEX, the request, the go-ahead, STOP) | `psat session`; `psat bridge start` (from SSH), `bridge status`, `bridge ping` |
| a probe at the PC (everything readable, as JSON, to paste) | `psat probe` |
| a facility user's chat | `psat session` at the PC, then labt-client pairs (labt's USER_GUIDE) |
| the command line | `psat --help` |
| the simulator | `PSAT_MODE=sim` |

## Documents

Start with [TESTING.md](TESTING.md), the [command inventory](docs/commands.json) and
[commissioning evidence](docs/commissioning.md). For the first Windows serial check, see
the [SerialLoom and FLEX pilot](docs/serialloom.md).

`INSTALL.md` (installing on the instrument PC), `GUIDE.md` (how to build psat for the instrument),
`CHANGELOG.md`, `planning.md`.

Generated from labt's translator template (labt 2026.12.15.5); `copier update` brings its later changes.
