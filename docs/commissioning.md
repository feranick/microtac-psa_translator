# Live PSA commissioning

## 2026-12-16: installation and virtual link

See [where to resume](../TESTING.md#resume-here-after-2026-12-16) and the
[recorded observations](../tests/data/commissioning-2026-12-16.json).
Connection details and device identifiers are kept locally.

| Check | Result |
|---|---|
| Local automated suite | 66 passed: `.venv/bin/python -m pytest -q -rs -p no:cacheprovider tests` |
| Windows | Windows 11 Enterprise x64, build 26200 |
| Secure Boot | Enabled before and after driver installation |
| FLEX | File version 12.2.0.0; closed during installation and pair tests |
| Existing translator | psat 2026.12.16.1 in `C:\Program Files\psat`; its real-instrument backend remains a template |
| Connected instrument | PnP identifies `Microtrac Sync Analyzer` and `Microtrac Sync Serial Port (COM3)`, both healthy. Physical model label not yet checked. |
| Previous virtual driver | com0com 3.0.0.0 installed; two pair devices report errors. Left unchanged. |
| FLEX Link pilot | Installed in `C:\Program Files\PSA FLEX Link`; installed runtime lists COM1/COM3 as non-SerialLoom ports |
| SerialLoom | 0.5.1 installed in `C:\Program Files\SerialLoom`; USBip emulated host controller healthy |
| Driver catalogs | `usbip2_filter.cat` and `usbip2_ude.cat` both Valid, Microsoft Windows Hardware Compatibility Publisher |
| Virtual routing | One running pair, `PSA-FLEX-pilot`, COM4 <-> COM5, autostart off |
| Pair test over SSH | Passed both directions, exit 0 |
| Pair test in desktop session 1 | Passed both directions, exit 0, 12:12:51 EST |
| FLEX acknowledgement over SSH | Passed: `K` on COM5 in 2.005 s |
| FLEX acknowledgement in desktop session 1 | Passed: `K` on COM5 in 2.001 s at 12:18:42 EST |
| Set Zero | Operator-authorized command `3` sent once over SSH; FLEX returned only `K` after 39.023 s |
| Ground-coffee SOP | Loaded exact saved SOP `CAFFE`; FLEX readback shows Base SOP `CAFFE`, `User Modified: NO` |
| Ground-coffee Run | One operator-authorized `4`; FLEX returned `S` after 43.436 s, then completed record 27 / run 1 of 1 at 12:41 PM |
| Result access | Auto-exported CSV successfully copied and parsed; no trailing protocol byte was pending after completion |
| Restart/sign-out/account persistence | Not tested |

Use **COM4 for FLEX Remote Control and COM5 for the probe**. Keep physical instrument ports,
especially COM3, out of this pair. The earlier S3000/S3500 inference described a service archive;
the live connected device identifies as Sync.

### Installation evidence and backup

The Windows-built pilot setup SHA-256 matched locally and on the PC:

```text
1780ddc82d97477ed0ce31f2666476a90f309a1f748eab367f2fd4deaaec0f2e  PSA-FLEX-Link-2026.12.16.1-x64-setup.exe
```

Its bundled SerialLoom installer matched the expected upstream digest:

```text
76f883fb7ecca472963ded976856577bb8af2581db5ce02ac6087e8f3c1aab80  SerialLoom_0.5.1_x64-setup.exe
```

Reports and provisioning scripts are on the PC under
`%USERPROFILE%\psa-commissioning\2026-12-16`. Before any FLEX setting changes,
`C:\Microtrac\FLEX 12.2.0\Config\config.mdb` was copied there as `config-before.mdb`.
The database backup stays on the PC and is not part of this public repository.

Evidence files include `baseline.json`, `serialloom-install.json`, `serialloom-status.json`,
`serialloom-pair.json`, `ports-before-serialloom.json`, `ports-after-serialloom.json`,
`pair-ssh.json`, `pair-desktop.json`, `pair-desktop-context.json`, `pair-phase-complete.json`,
`flex-ping-ssh.json`, `flex-ping-desktop.json`, `flex-ping-desktop-context.json` and
`setzero-ssh.json`. SOP inspection added `flex-uia-windows.json`, `flex-sop-combos.json`,
`flex-select-caffe.json`, `flex-confirm-load.json`, `flex-commit-caffe.json` and screenshots.
The one-time provisioning/test task was removed after completion. At 12:15 EST, Secure Boot
and all four present COM devices were healthy; FLEX had been opened in desktop session 1,
and its configuration database still matched the pre-test backup.

### Session and port findings

SerialLoom runs without elevation in the existing signed-in desktop session 1.
Its per-user `settings.json` under `%APPDATA%\io.github.serialloom` has automation enabled
for commissioning, the USB backend selected and start-with-Windows disabled. Its helper
service was installed by the upstream installer. No login trigger was added for the pilot.

The CLI request `pair COM5 COM6 --name PSA-FLEX-pilot` returned **COM4 and COM5**.
Windows PnP, pySerial and the running connection all agreed on COM4/COM5; the pair was tested
using those returned names. Do not assume requested COM numbers were applied.

Both new ports matched the SerialLoom USB ID 1209:0001 and parent serial checks.
Verify the probe endpoint against the running pair before every live session.

SerialLoom's control CLI returned Access Denied (exit 3) over SSH; it worked from the
desktop session. Provisioning therefore used its official CLI in that user's interactive
session through a one-time scheduled task. The serial data path itself worked over SSH.

### Pilot observations and remaining checks

1. Completed: FLEX Remote Control was configured on COM4 / 115200 / CR LF and enabled in
   the live measurement display. One acknowledgement check passed from SSH and one from
   desktop session 1. Both returned only `K` after approximately two seconds. No motion,
   measurement or sample-delivery command was sent.
2. To repeat an acknowledgement check:

   ```powershell
   $dir = 'C:\Program Files\PSA FLEX Link'
   & "$dir\runtime\python.exe" -B "$dir\flex_link.py" ping COM5
   ```

   Expect only `K`. Stop on `L`; never automatically send `R` or retry a failed exchange.
   An acknowledgement proves the remote link only.
3. Compare read-only data requests with FLEX's displayed tables and exported results;
   map the still-unknown summary/table fields in `flex_remote_control.md`.
   The live Select Saved SOP combo contains 27 named SOPs, including `CAFFE`, `COFFEE` and
   `COFFEE_MYSTERY`. The earlier zero-entry result came from a stale native control handle.
   `CAFFE` was selected exactly and FLEX's confirmation dialog was accepted once. Readback
   shows Base SOP `CAFFE`, `User Modified: NO`.
4. Set Zero and one Run have now been tested with explicit operator readiness. Set Zero
   returned `K` after 39.023 s. Run returned undocumented `S` after 43.436 s while data
   collection was still active. The port closed immediately after that response. No byte
   was pending on reopening. This cannot rule out a later reply. Treat `S` as intermediate
   and detect completion from the matching export,
   database record or UI state. Do not retry automatically. Sample-delivery commands remain untested.
5. Check restart/account persistence during a suitable downtime window, then restore the
   original Remote Control settings and commissioning-only automation state as appropriate.

## 2026-12-16, command discovery and result workflows

See [TESTING.md](../TESTING.md) for pass criteria and [commands.json](commands.json)
for individual selectors. The post-run FLEX screen for record 27 showed Sync, **2R DRY TURBO**,
Remote Control Active and run 1 of 1. The earlier archive's wet SDC settings cannot establish
which accessories are connected here. No sample-delivery command was tested.

| Case | Evidence | Outcome |
|---|---|---|
| W1 pilot | Title, ID 1, ID 2 each acknowledged with K in 2.002, 2.001 and 1.999 s. Values appeared on the screen and in the CSV. | Observed. Separate restoration and boundary checks remain open. |
| R0/R1 | COM5, ASCII `1` → K (2.001 s), ASCII `701` → N (2.003 s). | Link passed. Loading factor read blocked. No payload, retry, control handover or further selectors. Current display at the instant of R1 was not independently captured. |
| R5 | Original `MTData_16_12_2026_12_41_15.csv`, 1360 bytes, SHA-256 `27e007419f0227039aa62815425a355b7dcdc1cbd8bf601514c217612557b8a3`. | File reader ran directly on Windows over SSH and locally. Both yielded record 27, D10/50/90 of 99.21/372.9/812.1 µm and 50 channels. The three peak diameters match the FLEX display. |
| P1 | Local Python 3.14, psat 2026.12.16.2, `python -m pytest -q -rs -p no:cacheprovider tests`. | 98 passed. Package built with the replay CSV included. |
| C1/C2 partial | Packaged simulator over MCP stdio, summary `20261216_125708_284_6e5a`, detail `20261216_125708_706_9941`. | D50 372.9 µm, same SHA-256 across both reads, all 50 channels in detail. Validation refused measure. Fresh chat and Windows installation tests remain open. |

The bundled replay changes identifiers and line endings. Its hash differs from the
original. The HTML report provides loading factor 0.1815, transmission 0.989 and RMS
residual 0.150%. These values do not come from the CSV or the refused serial read.
The PC still has the earlier installation. The new code was exercised without deploying it.

## 2026-12-16, binary selectors and SOP snapshots (2026.12.16.3)

The first R1 refusal above is resolved. Inspection of the installed FLEX 12.2.0 handler
confirmed numeric byte conversion. Two read-only sessions on COM5 used the corrected
format, one ping plus 701 and one ping plus 702–708. All returned K after 2.000–2.002 s.
No change of record, setting or control was requested. The exact frames are in
[sync_display.json](../psa_translator/sim/sync_display.json).

| Case | Outcome |
|---|---|
| R1 | Passed on the coffee result. Loading factor 0.1815 agrees with the report. |
| R2 | MV, MA and MN agree with record 27. A second record is outstanding. |
| R3 | All ten percentiles and three populated peaks agree. 706 returned ten zero pairs against empty Size Percent cells. A populated example remains open. |
| R4 | All 150 numeric values across 50 channel rows matched the original CSV. Confirm on another record. 709 is zeta-specific and was excluded. |
| R6 | Read the existing two-list chooser capture `flex-sop-combos.json` from 12:34:45 EST on the PSA PC. Both agree on 27 saved names after excluding the blank and LAST USED. Search returned COFFEE and COFFEE_MYSTERY for coffee and CAFFE for caffe. Windows parsed the new capture script. Running it against the open chooser and live active-SOP readback remain open. |
| P1/C1 | 108 local tests passed. Packaged simulator over MCP stdio returned two coffee matches from three examples (`20261216_130408_072_5a5b`), then summary and all channels (`20261216_130408_293_7bd3`, `20261216_130408_725_2e2f`). |

The Access provider refused read access to the configuration backup. No database access
is required by the snapshot workflow. Keep the recorded SOP list separate from current
state. Only the standalone probe was used for live serial traffic.

## 2026-12-16, current SOP and display workflows (2026.12.16.4)

R6 passed for direct desktop readback. With the chooser closed the reader refused.
With Measurement SOP open, FLEX's label and value rectangles overlapped by three pixels.
The reader now checks row alignment and the label midpoint and rejects ambiguous values.
The desktop capture and a second read through Python both showed **CAFFE, User Modified YES**.
The earlier NO was observed immediately after loading CAFFE. The cause and timing of the
change are unknown. This check made no selection and establishes no settings for record 27.
Both lists agreed on 27 saved names, unchanged from the previous snapshot.

| Case | Evidence | Outcome |
|---|---|---|
| R6 | PSA commissioning folder, `psat-r6-confirmed.json` at 13:10:39 EST and `psat-r6-verified.json` at 13:11:19 EST | Live desktop reader passed. Temporary probe tasks removed. |
| R7 | Eight May 7 channel-only tables, short hashes `df1e091e`, `83306c82`, `801ad2e6`, `acaf8555`, `40858e1e`, `c0daef81`, `89ce221e`, `366ed5b0` | Four horizontal blocks per file. Each yielded 50 channels totaling 100%. No record IDs. These cannot complete R2 or R4. |
| P1 | Local suite and isolated wheel build. Packaged reader script, chooser lists, CSV and serial frames present. | 116 tests passed. |
| C4/C5 partial | Packaged simulator via MCP stdio, `20261216_131555_629_17d2` and `20261216_131555_846_bad7` | Separate reads returned CAFFE with modified flag and 50 channels with a null record. Combined request refused. All channels agreed with the simulated export. |
| C4/C5 partial | Isolated Windows wheel replay with the PSA PC's Python, `20261216_131628_651_a286`, `20261216_131629_081_208c`, `20261216_131629_305_f47b` | Simulated bridge call and inline requests passed. Display and file channel tables agreed. No live serial queries or changes to the installation. |

The installed psat is still 2026.12.16.1. The staged wheel was extracted into a temporary
directory for simulation. Test installed workflows and fresh chat separately. Only one
timestamped MTData CSV was present. A second independently identified live comparison and
a populated Size Percent example remain open.

## 2026-12-18: changes after commissioning (2026.12.18.3)

`read_sops.ps1` now searches FLEX's own top-level windows (by FLEX's process ID) and what is inside them, not the
whole desktop. R6 and C4 above were observed with the earlier search, on 2026-12-16. Run R6 (saved SOP names, with
CAFFE and COFFEE, and the current SOP with its modified flag) and C4 (from a fresh chat, chooser open, then closed,
then the bridge offline) again with 2026.12.18.3 installed, and record them here. Nothing else in 2026.12.18.3
changes how psat talks to FLEX.

2026.12.19.3 changes how a display read waits on FLEX: STOP is checked during the wait for FLEX's reply and while
its data arrive, not only between selectors. Commands and the 0.6 s quiet interval are unchanged. At the PC, press
STOP once during a `display_result` and record: how soon it ended, that psat sent nothing more, and that the next
request refused or cleared any late byte from FLEX (F1). The newest-export choice also changed (stray
`MTData_*.csv`); that is checked offline (F2).
