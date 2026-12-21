# Live PSA commissioning

## 2026-12-16: installation and virtual link

See [where to resume](../TESTING.md#resume-here) and the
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

## Archive audit

December 18, 2026, source dcde241. SSH timed out before the banner on three attempts.
RDP TCP connection timed out as well. Windows package versions and FLEX state remain
unconfirmed. No commands reached FLEX. Offline record 27 replay matched MV, MA, MN,
percentiles, peaks and 50 channels. Loading factor and Size Percent remain unchecked.

R8 on local copies found 14 MDB files, 12 with R_S3_CALC rows. All 406 rows had
finite std_ma, std_mn and std_mv. Joining std_vol_id to R_ARRAY_ITEM.array_id gave
390 arrays of length 72 and 16 of length 70. All totals were within 0.001 of 100.
These are calculation rows, potentially including averages or deleted records.
Do not truncate to 50 or assume bin order. For R9 compare one record per layout
with FLEX, matching run_data_id to R_GENERAL_DATA and checking item_id order,
bin edges, units and rounding. A database ID alone cannot establish the UI record.

To reproduce from the repo with Node 24 and a directory of local copies, set
MDB_DIR to its absolute path. The audit prints aggregate counts only.

```sh
deps=$(mktemp -d)
npm install --prefix "$deps" --ignore-scripts --no-audit --no-fund mdb-reader@3.2.2
NODE_PATH="$deps/node_modules" node tools/audit_mdb.cjs "$MDB_DIR"
```

### R8 follow-up

[Direct retrieval and mapping](mdb.md) now covers all 406 rows and compares
standard passing tables against eight archived exports. The earlier instruction
against blind truncation still applies. R9 remains open for UI verification.

### December 18, offline database studies

R8 passed in the local development checkout. In 31 PDF comparisons matched
by run ID and three means, the acquisition minute, peak triples, run duration,
set-zero duration and run count agreed in all 31. Title, IDs and SOP strings
were present in extracted report text. Raw configuration codes were not
independently decoded. An acquire_time field disagreed with the report while
the complete acquire_date timestamp agreed.

MCP stdio on the Mac with an isolated test profile searched 14 local databases
(406 results, no skipped databases), filtered by date and sample ID, retrieved
one exact run and fetched its plot. Requests 20261218_094803_415_ff25,
20261218_094805_059_16a9 and 20261218_094806_915_0ca8 used temporary storage.
A locally built wheel also searched all 14 files and read a detail record.
147 Python tests passed, one viewer check skipped without a display. Three
Node tests passed. Installed Windows C7 and interactive R9 remain open.

### December 18, legacy arrays and settings

[Settings and legacy evidence](mdb.md#interpreting-measurement-settings) records
the manual mappings, cohort differences and alternative grid tests. MCP stdio
filtered 14 wet and 392 dry runs from the local copies. ExampleDB wet and dry
retrievals returned 70 native values, 64 and 50 provisional channels respectively,
and labeled plots via get_file. Requests 20261218_095456_597_0251 and
20261218_095458_659_f862 used temporary local storage. No PC access.

### December 18, R10 DAT comparison

[DAT recovery evidence](dat.md) covers both local MDB folders. Stdio MCP
requests 20261218_100111_292_1b4e and 20261218_100111_508_574a enumerated
382 exports and retrieved one with both detector arrays. MDB detail
20261218_100113_568_f98a returned both arrays as well. Requests used an
isolated temporary profile. No Windows deployment or live acquisition.

### December 18, R11 calculated perspectives

[Offline evidence](perspectives.md) includes all 700 PDF rows and 280 DAT
percentiles. The local stdio client retrieved a calculated DAT Area page
(20261218_100645_555_0642) and MDB Number page (20261218_100647_403_b901).
Both returned 50 channels with basis-labeled plots. Temporary local profile.
165 Python tests passed, one viewer test skipped without a display.

### December 18, R12 mode estimates

[Peak audit](perspectives.md#peak-separation) compared 420 peaks across 195
multi-mode DATs. Local stdio request 20261218_101529_331_8e85 returned all
five shares of the March 10 example correctly. Request 20261218_101531_387_6e81
returned calculated Number peaks from an MDB. The isolated test profile was
temporary. 170 Python tests passed and one viewer test skipped without a display.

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

## December 21 reconnection

2026-12-21, P2. SSH hostname and interactive RDP both passed after December 18
timeouts. Balanced AC sleep timeout was zero (Never), DC 180 seconds. This
snapshot cannot establish the cause of the outage or long-term reliability.
Windows VERSION.txt reported psat 2026.12.19.5. FLEX 12.2.0.0, SerialLoom
0.5.1 and the December 16 FLEX Link pilot remain present. Sync and COM3
reported healthy. ExportData still held 382 DATs and 13 CSVs.

With FLEX closed, only COM1 and COM3 were present initially. Starting the
saved connection by CLI alone returned 3. Launching SerialLoom in the active
RDP desktop restored COM4 and COM5 but the first pilot test failed from
psat to FLEX. In that same desktop, running
`serialloom-cli.exe start PSA-FLEX-pilot` returned 0. The installed pilot
`flex_link.py pair COM4 COM5` then passed both directions over SSH.
Temporary interactive launch tasks were removed. Autostart remains off.
Port presence alone does not establish a working connection. Repeat P2
with FLEX closed before R0. No physical port was opened by the pilot.

## December 21 desktop commissioning

U1–U3, installed psat 2026.12.19.5, FLEX 12.2.0.0, operator RDP desktop.
[Inventory and reproduction](flex-controls.md) and [sanitized evidence](../tests/data/commissioning-2026-12-21.json).
Raw D01–D30 evidence is in the PSA user's psa-commissioning directory,
including .before, .err and panel captures where applicable. Preliminary
psat-uia-1221*.json files are in the user home. 1221d identifies native
captions. 1221h distinguishes MSAA child links. Temporary launch tasks removed.
The installed and archived executable hashes agreed. No installation,
measurement, background, local-control override or physical action.

| Evidence | Observation |
|---|---|
| R0 | Before desktop testing the installed pilot sent ASCII 1 on COM5 and received K in 2.003 s. |
| D01–D07 | Already open. CAFFE and User Modified YES. Duplicate OpenSop sent nothing. Close restored the main window. D04 refused an ambiguous link. D05 captured the panel. Keeping the COM link in a wrapper prevented pipeline enumeration. D06 opened Measurement SOP by name and both fields matched. D07 closed it. |
| D08–D10 | Missing reference refused. Tools opened but the initial marker expected Enable while the active link actually said Disable. Confirmed by D10. |
| D11–D14 | On, off, off, on. Only D12 and D14 invoked the link. Both indicators agreed throughout. Post-restore ASCII 1 returned K in 2.001 s. No ping while disabled. |
| D15–D19 | Application and TurboSync panels opened. Initial exact marker tests failed. D16/D18 confirmed Open Database for Recall and Dry Feeder HOME. Neither link was invoked. D19 returned to Sample Measurement. |
| D20–D23 | Second named open confirmed CAFFE and YES. RemoteOn refused with the dialog open. Close enabled the parent. Duplicate close sent nothing. |
| D24–D27 | Destination checks passed for Application, TurboSync Control and Tools. RemoteOn again sent nothing. |
| D28–D30 | 805-pixel guard refused after a one-pixel desktop height change. D29 independently confirmed 804 with identical bottom layout. D30 verified exact bottom-aligned strip and returned to Sample Measurement with Remote Control active and No Setzero. |

These are standalone pilot results. The dialog was open at entry and closed
at exit. Confirm the modified setup before a supervised background or run.

The offline metadata audit found 3,275 typed fields and 1,407 candidate
event handlers. See the [coverage limits](flex-controls.md#remaining-coverage).
Windows PowerShell ran tests/desktop_guard.ps1 with the staged script as
-Source. All nine simulated decisions passed without interacting with FLEX.
Local regression on the merged checkout passed 188 Python and six Node tests.
Two Python skips were the Windows replay (run separately on the PSA PC)
and the graphical viewer (no local display).

## December 21 Measurement SOP Options

[U4 catalog](sop-options.md). Same RDP desktop and installed build. O01
verified CAFFE / YES. O02 opened Options, then the first reader failed on
an extra accessibility child. O03 verified the screen. O04 identified simple
child tabs. O05 surveyed nine pages. O06 added all seven lists of choices.
O07 Cancel returned to CAFFE / YES. O08–O10 reopened, surveyed and canceled
again. O11 closed the chooser and verified main enabled, Remote Control Active
and No Setzero. No physical command, OK or save. Evidence O01–O11 in the
operator's psa-commissioning directory. Compare O06 and O09 after excluding
transient handles. All 202 control observations matched. Eight of nine PNGs
matched byte for byte. Only the ID 1 highlight differed visually. The
configuration copies before, after each Cancel and after closing matched
byte for byte. Direct Windows file hashing was blocked by sharing while
FLEX was open, so hashes were computed on the copies.
Regression passed 192 Python tests and eight Node tests. The local Python
run skipped Windows guard replay and the graphical viewer. The offline
comparison found 109 fields and three differences. See U4 for scope.

## December 21 conversational setup

W2 and W1, operator selected COFFEE and approved the title and two sample
IDs. Raw evidence W01–W15 in the PSA user commissioning directory. Desktop
and link pilots, no installed student workflow. See the [coffee comparison](sop-options.md#coffee-method-comparison-and-live-readback).

- W01–W03 checked CAFFE / YES and previous identifiers, then canceled Options.
- W04 selected exact COFFEE in the load combo. W05 confirmed only the
  matching load question after checking the selected entry and owner.
  Readback COFFEE / NO. W06–W09 surveyed all pages and closed the chooser.
- W10 COM5 ping, Title, ID 1 and ID 2 returned K in 2.007, 2.004, 2.002
  and 2.001 s respectively. W11 read COFFEE / YES. W12–W14 verified
  exact text and canceled Options. Only the three requested values differed
  between the 200-control W07 and W13 surveys. The other eight page images
  matched exactly. A config.mdb copy after entry was byte-identical to the
  pre-selection baseline. LAST USED still indicated CAFFE at that point.
  Never substitute it for a live SOP read.
- The approved identifiers were intentionally retained. Decline and
  restoration tests remain open. No Set Zero, sample delivery or Run sent.
- W15 at 12:01:21 EST returned to the enabled main screen with Remote
  Control active and No Setzero. Background readiness requires a fresh
  operator confirmation before A1.

## December 21 supervised COFFEE measurement

A1 Set Zero returned K at 39.848 s. FLEX showed the 12:13 PM background.
The interruption preceded the Run command. A2resume confirmed the same
display. One authorized Run was sent at 12:18:42.718 EST. Evidence on the
PC in psa-commissioning includes A1zero.json, A2run.jsonl, A2progress.json
and A2finished.json. The same COM5 handle stayed open throughout.

| Seconds from Run | Observation |
|---|---|
| 43.521 | Uppercase S (53 hex) |
| 87.518 | New CSV initially empty |
| 87.673 | 1,339 bytes |
| 91.716 | Lowercase s (73 hex) |
| 106.734 | End observation. No K or additional bytes after Run. |

Progress window cleared. Raw byte substring match failed on doubled CSV
spaces. The standard parser normalized all three identifiers correctly.
MTData_21_12_2026_12_20_10.csv matched only run_data_id 28 in the copied
MDB across 50 channels. Record 28, acquisition 12:20:07.791, run 1 of 1,
COFFEE, Replicate 01, volume D10/50/90 96.88/373.6/746.9 microns.
The background display advanced to 12:19. Do not infer a universal
completion opcode from one trace or retry a run on S.

## December 21 second display comparison and empty feeder

R1–R4. Before and after captures R28before and R28after showed the same
12:20 acquisition, title and two IDs. R28tables.json on the PC recorded K
for the ping and each selector 701–708. All three means, ten percentiles,
the single peak and all 50 rows agreed with record 28's CSV. The serial
loading factor 0.1546 matches the MDB value 0.15458538516965664 rounded to
four places. The ten zero pairs in 706 correspond to blank export slots.
Still need a populated example. The redacted replay is tests/data/record-28.json.
Identity depends on external evidence because the serial data has no ID.

Two supervised empty-feeder A2 tests followed with COFFEE, EMPTY FEEDER TEST,
NO SAMPLE and Commission 01/02. Both had one Run command after acknowledgments
for ping and identifiers. Times below are seconds from sending Run. Logs and
desktop captures are under psa-commissioning on the PC.

| Evidence | S | Subsequent evidence | Last byte |
|---|---:|---|---|
| A2run, actual coffee | 43.521 | CSV filled 87.673, record 28 | s 91.716 |
| Empty01 | 43.496 | CSV 85.615, record 29 | s 87.837 |
| Empty02 | 43.368 | Calculation error logged 84.921, no new export or database change | E 181.893 |

Empty01progress and Empty02progress showed ongoing collection after S.
Record 29 is a workflow blank even though FLEX calculated a distribution.
Loading factor was 0.00007143390287693425. Exclude it from coffee analysis.
Empty02status and Empty02error showed a modal Volume Calculation Error.
Flex-20261221.log at 12:35:32.919 reports S3000CalcMain.CalculateStandardVolume
could not find SH0408.S3E. The file was absent under C:\Microtrac.
The installed FLEX folder held L0330.S3E, S0330.S3E and S20440.S3E.
Cause of the file selection remains unknown. No file substitution attempted.
After operator-authorized testing, the pilot acknowledged only that dialog's
sole OK button once. E arrived immediately afterward. Error timing includes
the modal wait. Empty02after showed the enabled main window and Remote
Control Active. The database copy matched the post-29 copy byte for byte.
Do not present record 29 as the result of the failed attempt. No retry.

### December 21 shutdown

At 12:59 local time EndLab1 verified Tools switched from Disable to Enable
Remote Control and the active marker count fell from one to zero. The normal
Windows close request succeeded and SSH confirmed FLEXUserInterface exited.
SerialLoom was left alone. The temporary desktop pilot checked the recorded
12:34 PM background timestamp in place of No Setzero, so its noSetzero
boolean means that timestamp matched. The repository guard is unchanged.
