# psat: planning

What is decided, what is next, and what was found at the instrument (with the date and the request id), newest last.

## 0. Setup (NEW_TRANSLATOR.md steps 1-6)

**2026-12-15, steps 1-4.** The repository held only `.gitignore` (on GitHub too), so steps 1-5 were done this day:
`NEW_TRANSLATOR.md` copied at labt 2026.12.15.5 (its checklist is ticked as steps pass), then
`copier copy --vcs-ref 2026.12.15.5 https://github.com/feranick/lab_translator.git .` with these answers
(`.copier-answers.yml`):

| Answer | Value | Status |
|---|---|---|
| `tool` | `psat` | Nicola's |
| `port` | 8943 (after innot's 8933; not used by any other translator) | confirmed by Nicola, 2026-12-15 |
| `package`, `prefix` | `psa_translator`, `PSAT` | the template's defaults for `psat` would be `psat_translator`; `psa_translator` chosen to match the repository's name |
| `title` | "the PSA" | placeholder, to confirm |
| `instrument_name` | "Microtrac PSA" | placeholder: the analyzer's model as on its label or in FLEX (Sync, S3500 series or Wave DLS: see section 1) |
| `software` | "FLEX" | from Nicola's screenshot of FLEX's About box, 2026-12-15 |
| `version` | 2026.12.15.1 | |

The placeholders change with `copier recopy --data title=... --data instrument_name=... --data software=...` (after
a commit), or by hand where they appear (`grep -rn "Microtrac PSA" .`). The maker is Microtrac (Microtrac MRB, part of Verder Scientific); the repository keeps its name `microtac-psa_translator`.

`.gitignore`: Copier offered the template's; it has the same entries as the repository's, in another order, so the
repository's was kept.

Step 4 ran in a Linux workspace with Python 3.14.6 (the Mac's own run is the same commands): `installer/labt.py
install`, `pip install -e ".[mcp,test]"`, `pytest -q tests`: **50 passed, 1 skipped** (the NSIS test). By hand, with
`PSAT_MODE=sim`: `psat validate examples/studies.json` ok; `psat run` gave request `20261215_163621_192_67a6`,
waiting for the go-ahead ("psat will move the PSA (shift to 1.5 mm)..."); `psat confirm ... yes`; finished,
`settle` waited 1.0 s, `shift` at 1.5 mm. The MCP server over stdio (an MCP client in place of the Claude app):
server `psat`, 8 tools (`study_format`, `validate_studies`, `instrument`, `run_studies`, `study_status`, `confirm`,
`cancel`, `jobs`), `validate_studies` on the examples ok.

**Next, step 5 and step 6's first tag** (one command: commit, tag 2026.12.15.1, push): the `tests` workflow on Linux
and Windows, and the `release` workflow's installer job, which builds `psat-setup-2026.12.15.1.exe`. Then, at the
instrument PC as an Administrator (step 6.2-6.5): run the setup; Start > psat > psat session; `psat connect` for the
Claude app's entry over SSH; with `PSAT_MODE=sim`, the examples from the chat; `operator.chat_answers` in the profile
for development; `psat admin init`, `psat profile show`, `psat profile set reviewed true`.

For labt: add 8943 (psat) to the taken ports in `NEW_TRANSLATOR.md` step 2.

## 1. The control surface

TEMPLATE: the PSA's SDK, its software's scripting, or its user interface (GUIDE.md, section 3): what was probed,
what it can set and read back, what it cannot.

**2026-12-15, the software** (Nicola's screenshots, `docs/vendor/screenshots/2026-12-15_FLEX_*.jpg`):

- **FLEX Application Software 12.2.0**, Microtrac Inc. (Microtrac MRB, part of Verder Scientific); Git-Commit
  9914cdf; built 20 October 2023; its About box lists a MATLAB build (2023-07-18T10:21:01, 64ecf19), so FLEX is
  at least partly a compiled MATLAB application; Windows 10 Pro (64) on the instrument PC.
- FLEX's Application panel: Database (Open Database for Recall, Change Database, Create New Database); Open Analyzer
  (**Sync Analyzer, S3500 Series Analyzer, Wave DLS Analyzer**: FLEX drives all three families); Application (Exit,
  Help, About); Configuration (Hardware Configuration, Configure Data View); Security.
- To find out: which analyzer this PC drives (sets `instrument_name`); where FLEX's database lives and in what
  format; what FLEX's Security section enforces (accounts in FLEX itself, beside labt's).

**2026-12-15, archived FLEX folder** (Nicola's copy of `C:\Microtrac\FLEX 12.2.0`).
The live Sync configuration and CSV export below supersede these archive assumptions.

- **The analyzer**: an S3000-family bench (FLEX's configuration: `bench_type` 14, bench on COM1, the Sample Delivery
  Controller (SDC) installed, the ASVR on COM2; its error log has `S3000_COLLECT_STATUS_CODES_CANCELLED`, and "not
  found" for the Sync and Wave analyzers). Most likely an **S3500 series** analyzer with the SDC (wet): to confirm at
  the PC (its label, Hardware Configuration).
- **FLEX**: a .NET Framework 4.7.2 WinForms program (`FLEXUserInterface.exe`), with MATLAB components for the
  calculations. No published API, no network service, no scripting.
- **FLEX Remote Control**, a documented FLEX feature: another program sends one-byte commands to FLEX over RS-232
  (Title and sample IDs, Set Zero, Run, Sample Loading, the SDC's Fill, Drain, Rinse, Flow, Ultrasonic, Dilute, and
  data requests), and FLEX answers each (`K`, `N`, `L`, `E`, `D`). Its own document ("Microtrac FLEX Remote Control")
  is not among the manuals; what psat found is in `docs/flex_remote_control.md`, read from the configuration pages of
  the User Manual and from FLEX 12.2.0's program itself. **Local control comes first**: any button a person presses
  in FLEX makes it answer `L` to every remote command until `R` is sent.
- **Results**: FLEX's Auto-Export, already on at this PC, writes every measurement to
  `C:\Microtrac\FLEX 12.2.0\ExportData\MTData_<date>_<time>.DAT` in the "Importable" format (everything the
  database holds for it: User Manual, Appendices A and B). The databases are Access `.MDB` files
  (`C:\Microtrac\FLEX 12.2.0\Databases`, one per project); `config.mdb` holds the hardware and measurement SOPs.
- FLEX's log, `C:\Microtrac\FLEX 12.2.0\Logs\Flex-<yyyymmdd>.log` (start, close, USB errors), and its error log,
  `FlexErrorLog<yyyy>.log`.

**Decided (2026-12-15)**, GUIDE.md section 3's order:

1. **The control surface is FLEX Remote Control** (the software's own way to be driven: section 3's second case,
   like ls6t's scripting), not UI Automation. psat talks to it through a serial link between two ports of the same
   PC (a virtual null-modem pair such as com0com; or two USB-serial adapters and a null-modem cable): FLEX listens on
   one, psat (pyserial) opens the other. A serial port is not tied to a desktop session, so the bridge may not be
   needed (to try over SSH first: GUIDE.md section 3); FLEX itself runs in the desktop, with its live measurement
   display open and Remote Control enabled.
2. **A study's result is FLEX's own exported file** (CSV on the commissioned PC, parsed by psat),
   read back, never what psat asked; the `7` requests only for a quick look.
3. **`L` is a person at FLEX**: psat reports it and stops. It never sends `R` by itself: taking control back from a
   person is a go-ahead of its own.
4. The simulator speaks the same protocol (bytes in, `K`/`N`/`L`/`D`/`E` out, an exported file written), so the
   runner and its tests use the same code as the instrument (pyserial's `loop://` in the tests).
5. **Microtrac's manuals stay out of the repository** (it is public, and they are Microtrac's): they are on the PC,
   in `C:\Microtrac\FLEX 12.2.0\Manuals`; `docs/` holds psat's own notes on them.
6. **Ask Microtrac for "Microtrac FLEX Remote Control"**: the commands' documentation, and whether they hold for
   later FLEX versions.

**To find at the PC** (phase 1, before any code that sends a command):

- the analyzer's model and serial number; whether the SDC is the wet sample handling used;
- a free pair of COM ports for the link (see the SerialLoom pilot below); FLEX's Remote
  Control tab set to one of them, 115200 baud, delimiter CR LF;
- whether Remote Control stays enabled across FLEX restarts, or is enabled each time (Tools menu);
- `1` answered `K` from psat's side, over SSH as well as at the desktop;
- when `K` arrives for `4` (Run) and `3` (Set Zero): at the start or the end of the measurement; how long each takes;
- what `7`01-09 return for a recalled measurement, beside FLEX's own tables (a screenshot each);
- the newest exported `.DAT` beside the same measurement in FLEX (Appendix A's layout).

## 2. The study kinds

TEMPLATE: the kinds a person will ask for, their keys and units, which need the go-ahead.

**Proposed (2026-12-15), to settle after phase 1**, read-only first (NEW_TRANSLATOR.md step 10):

| Kind | What | Go-ahead |
|---|---|---|
| `diagnostics` | the admin's: FLEX running, Remote Control answering (`1`), local control or not, the newest export | no |
| `last_result` | the newest exported measurement, parsed: identifiers, SOP, the distribution (size, % channel, % passing), the percentiles and summary values, in FLEX's units | no |
| `identify` | sets Title, Sample ID 1 and 2 (`0`, `8`, `9`), read back from the next export | no (nothing moves) |
| `set_zero` | the background (`3`): the SDC circulates the carrier | yes |
| `measure` | Set Zero if asked, then Run (`4`) with the current SOP; the result is its export, matched by time and identifiers | yes |
| `sdc` | Fill, Drain, Rinse, Flow on/off, Ultrasonic, Dilute (`2` + c) | yes |

The SOP is chosen in FLEX by a person (Remote Control has no command for it): psat reports which one each result
used.

**2026-12-17, plots (labt 2026.12.17.5).** `last_result`, `result` and `display_result` each write a plot page
(`<study>/plot.html`, named in the result as `plot_file`; the chat fetches it with `get_file`): FLEX's 50 channels,
`%Chan` and `% Pass` against `Size(um)`, every channel as exported, the export's Title, Db Rec#, IDs, acquisition
time and sha256 under the plot (`psa_translator/plot.py`). The read always takes every channel for the page;
`channels: true` still decides whether they are also in the answer. No y label: whether `%Chan` is by volume,
number or area is the SOP's, and the export does not say. `psat view` (labt's view window) shows the newest FLEX
export, chosen as `last_result` chooses it, read from the file only; a measurement appears once FLEX has exported it.
**Open, for labt: a log size axis.** labt's plot page and view window draw linear axes only; FLEX's channels are
geometric (0.289 to 1408 µm), so on a linear axis the 37 channels below 100 µm share the first sliver of the plot
(the simulator's coffee export), and a sub-micron sample would not be readable. To ask labt for an `x_log`
option on both; psat sets it once there.

## 3. Phases at the instrument

**2026-12-16, phase 1 link check proposed.** The installed com0com driver reportedly fails to load with
Secure Boot enabled. Try [SerialLoom 0.5.1](docs/serialloom.md) and `tools/flex_link.py` with a dedicated
virtual pair. The standalone probe passed both directions on macOS pseudo-terminals and received a
simulated `K` after 2.1 seconds. Windows driver loading, bidirectional transfer, FLEX's
`1` response and session persistence are pending at the PC.

**2026-12-16, live commissioning started on the PSA PC.**
The local automated suite passed (66 tests). The live PC runs Windows 11 Enterprise x64,
build 26200, with Secure Boot enabled and FLEX 12.2.0.0. Its connected device identifies as
**Microtrac Sync Analyzer**, with the Sync serial port on **COM3**, both healthy. This supersedes
the earlier S3000/S3500 inference from the service archive; the physical model label is still
to be checked. Existing com0com devices report errors and were left unchanged.

Installed the checksum-verified FLEX Link pilot and SerialLoom 0.5.1. The USBip controller is
healthy, both bundled driver catalogs have valid Microsoft signatures, and Secure Boot stayed
enabled. The actual dedicated pair is **COM4 (FLEX) / COM5 (probe)**; it passed both directions
over SSH and in the signed-in desktop session. FLEX itself has not yet been commanded.
The next check is `1` -> `K` with FLEX idle in its live measurement display and Remote Control
enabled on COM4 at 115200 baud, CR LF. The [commissioning record](docs/commissioning.md)
tracks evidence, configuration backup, effective port names and remaining checks.

**2026-12-16, FLEX acknowledgement passed.** With FLEX Remote Control active on COM4 at
115200 baud / CR LF and the live measurement display open, a single `1` sent through COM5
returned `K` in 2.005 s over SSH. A separate one-shot check in desktop session 1 returned
`K` in 2.001 s. No motion, measurement, sample-delivery or `R` command was sent.

**2026-12-16, Set Zero passed.** After the operator confirmed readiness,
command `3` was sent once over SSH. FLEX returned only `K` after
39.023 s, consistent with acknowledgement after Set Zero completes. The command was not
retried; no `R`, Run or sample-delivery command was sent.

**2026-12-16, ground-coffee SOP selected.** FLEX's live Select Saved SOP combo contains 27
named SOPs, including `CAFFE`, `COFFEE` and `COFFEE_MYSTERY`. (An earlier zero-entry read used
a stale native control handle.) The exact `CAFFE` entry was selected, its "Do you want to load
this SOP?" dialog was accepted once, and FLEX readback changed from Base SOP `COFFEE`,
`User Modified: YES` to Base SOP `CAFFE`, `User Modified: NO`.

**2026-12-16, ground-coffee auto-sequence passed.** With a sample loaded and the operator's
explicit authorization, the identifiers were set to title `Codex ground coffee CAFFE`, sample
ID 1 `ground coffee`, and sample ID 2 `CAFFE`, then one Run (`4`) was sent. FLEX returned
undocumented `S` after 43.436 s while collection was still running. The run later completed as
database record 27, run 1 of 1, acquired 12:41 PM. No trailing serial byte was pending. The
translator must treat `S` as started/in progress and await a matching export rather than retry
or report completion. Auto-Export produced a parseable CSV with the full channel distribution,
percentiles, peaks and summary values, plus graph JPEG and information HTML artifacts.

**2026-12-16, first read-only workflows (2026.12.16.2).** [TESTING.md](TESTING.md)
and [commands.json](docs/commands.json) now track the known selectors and commissioning
cases. R1 returned N for 701 following a clean ping. Leave its cause open. The completed
coffee display showed DRY TURBO. Keep the SDC cases blocked pending accessory verification.
The first pilot closed the port on S, so the next supervised A2 must observe the same open
port through completion. The [evidence log](docs/commissioning.md) records the file replay.
Next, check the installed export reader and a fresh chat (C1–C3), resolve read framing
and model applicability, then validate SOP reads before enabling any writes.

**2026-12-16, display reads and saved SOP search (2026.12.16.3).** Binary selectors
resolved R1. All eight applicable reads worked on the coffee result, including the entire
distribution via 708. See [the updated mapping](docs/flex_remote_control.md). The agent can
search a saved two-list capture with `list_sops`. Next validate a fresh capture and current
SOP readback, then compare unchanged display settings on another known result. Check a populated
Size Percent table when available. No automatic SOP load or record switch.

**2026-12-16, read-only integration (2026.12.16.4).** The live R6 reader found 27 saved
SOPs and CAFFE with User Modified YES. See [commissioning](docs/commissioning.md) for the
earlier NO and the time of each check. `current_sop` uses the open desktop chooser.
`display_result` uses a verified virtual endpoint with dialogs closed. Both passed packaged
simulator checks. Eight archived channel tables passed offline parsing without record IDs.
Next compare a second identified result under the same display configuration (R2–R4),
then check the installed workflows and fresh chat (C1–C5). Keep writes disabled.

**2026-12-18, remote commissioning.** See [resume checklist](TESTING.md#resume-here).
Source 2026.12.17.2 includes plot retrieval and the export viewer. Windows inventory
pending connectivity. R8 found two native array lengths. Next verify R9 by manual
recall and export comparison, then R2–R4 when display access is available. C1–C6
remain installed acceptance checks. No new measurement required.

**December 18, direct retrieval.** [Offline reader and evidence](docs/mdb.md).
Next obtain paired 70-entry examples, resolve the 0.01-point discrepancy and
check the recalled record against its database and time. No new run needed.

**December 18, CLI and MCP archive studies.** database_search and database_result
passed [offline checks](docs/commissioning.md#december-18-offline-database-studies).
For deployment ensure Node and the MDB reader are available to the server account.
Next check C7 on the installed build, R9 in FLEX and the outstanding 70-entry mapping.

**December 18, legacy grid.** [Archive tests](docs/mdb.md#how-much-of-the-legacy-grid-is-verified)
support wet 64 and dry 50 nominal channels from 70 values. Still need paired
legacy exports for exact labels and tails. Verify stored versus displayed
perspective during R9. Keep cohort-derived hardware labels separate.

**December 18, DAT recovery.** See [R10](docs/dat.md). Four matched exports
have different calculation perspectives. Preserve these alongside the MDB
results. If a newer archive becomes available, recheck the nine unmatched
acquisitions using both detector traces before inferring that records were lost.

**December 18, calculated perspectives.** [R11](docs/perspectives.md) reproduces
all available Number and Area channel tables. Test independent examples with
fine tails and tied corrections. Percentile interpolation remains approximate.
Peak decomposition remains open.

**December 18, calculated peaks.** [R12](docs/perspectives.md#peak-separation)
adds estimated peaks for all three calculated bases. Check independent records
near the 0.20-point rise and 1% tail thresholds, ambiguous corrections, and
additional four- or five-mode distributions. Width interpolation remains approximate.

**2026-12-18, review of 2026.12.18.3** (the external audit pass, 8d3dc54). Its 139 tests pass on Linux, with the view
window's under a virtual display.

- `read_sops.ps1` now finds FLEX's top-level windows by FLEX's process ID, then searches inside each, not the whole
  desktop. Sound: the SOP choosers' drop-down lists are top-level windows of the same process, so they are still
  found. It is a commissioned path, though: **R6 and C4 must be run again at the PC with 2026.12.18.3 installed**
  (docs/commissioning.md, 2026-12-18).
- `build_installer.doc_links_to_repo` now sends every relative link to a file the setup does not ship (not only
  `.md`) to GitHub at the version's tag, so README's and TESTING's links to `tools/`, `docs/*.json` and `tests/data/`
  work in the installed HTML. That file is the template's: **labt should take the same change**; until it does, a
  `copier update` may stop there, and psat keeps its own version.
- Also done there: `TESTING.md` installed; `PSAT_EXPORT_DIR` and `PSAT_SOP_SNAPSHOT` in `psat settings`; the setup
  checks pySerial; the endpoint's serial compared in any case; a non-object study lists this mode's kinds; the
  heartbeat's placeholder text replaced; `psat view`'s cache keyed by the export's full path.

Left open by that pass, with what I propose (none applied):

1. **Stray `MTData_*.csv` against F2.** Today any `MTData_*.csv` that is not FLEX's name breaks `last_result` and
   `psat view` until deleted. Ignoring such files outright would break F2 if FLEX ever renamed its exports (an older
   export would be returned in place of the newer one). Middle way that keeps F2: ignore such a file only when it is
   older than the newest export with FLEX's name; when it is newer, refuse and name it.
2. **STOP during a display read.** STOP is now seen only between selectors (6 to 12 s on a silent port). Checking
   it while FLEX's one-byte answer is awaited (in 0.2 s slices of the same 6 s) and between blocks of its data
   sends nothing more, keeps the 0.6 s quiet interval and leaves a late answer for the next request to refuse, as
   F1 requires. Needs F1's replay tests and one live STOP at the PC.
3. **`facility._reach()` with `reachable: None`.** `ExportReader.status()` says `reachable: None` (it reads
   configuration only), and `_reach()` takes anything not true as unreachable: on the instrument, every facility
   session would be refused. To settle before phase 5 (the facility): for example, reachable unless `False`, and
   not when the export folder is missing.
4. `flex_link` imports pySerial at module level, so its pure helpers and their tests need pySerial (a declared
   dependency): optional.
5. Not a bug: `exports.timestamp()` and case. `NAME` ignores case and `strptime` matches its literal `MTData_` in
   any case too (a lowercase `mtdata_...csv` parses; tested).

**2026-12-19, a third-party audit, 2026.12.19.3** (b607d85). It settles items 1 to 3 above; reviewed and checked
again here, separately from its own tests (147 pass with labt 2026.12.19.2 and mcp 2.4.0, also with every
default-encoding warning made an error; the view window's under a virtual display):

1. **Stray exports, F2 kept.** An `MTData_*.csv` that is not FLEX's name, or not a real date, is ignored when it is
   older than the newest export with FLEX's name, and refused, by name, when it is as new or newer or when there is
   no such export. Checked: `MTData_notes.csv` one second older is passed over; one second newer is refused and
   named; `result` with an explicit file name still reads.
2. **STOP during a display read.** FLEX's one-byte answer is awaited in 0.2 s slices of the same 6 s, its data
   read between STOP checks, the 0.6 s quiet interval unchanged; a stop sends nothing more and keeps what had
   arrived in `captures`. Checked: on a silent port, STOP after 0.5 s ended the read at 0.50 s with one byte sent.
3. **`facility._reach()`.** `reachable: None` (configuration only) is reachable when the export folder is there;
   `False`, or the folder missing, is refused with its reason. Checked on the instrument's configuration: folder
   there, reachable; folder missing, "FLEX export directory unavailable".

Still open: item 4 (`flex_link` imports pySerial at module level; optional). At the PSA PC: R6 and C4 again
(`read_sops.ps1`, 2026.12.18.3); one live STOP during `display_result` (2026.12.19.3, F1 on the real SerialLoom
link); R2 to R4 on a second identified result; C1 to C6 from a fresh chat; then phase 5, the facility, now that a
facility session can reach the instrument.

**2026-12-21, desktop U1–U3.** See [commissioning](docs/commissioning.md#december-21-desktop-commissioning).
Named SOP open/close, blocked and duplicate requests, Tools remote off/on and
restored ping passed on the operator desktop. Review the modified CAFFE setup
before coffee. Further inventory priorities are SOP Options, database recall
and reports. Validate the desktop bridge independently before MCP exposure.

**2026-12-21, U4.** [SOP Options](docs/sop-options.md) read and Cancel
verified. Only three identifier differences found. CAFFE uses GLASS,
transparent and spherical. Confirm those assumptions with the operator.
Remaining work includes general grid readback and database recall controls.

**2026-12-21, W2/W1.** [Live COFFEE selection and ID readback](docs/commissioning.md#december-21-conversational-setup)
passed through commissioning pilots. Recheck live state before supervised A1.

## December 21 commissioning handoff

[Live evidence and shutdown](docs/commissioning.md#december-21-shutdown).
Record 28 completes the second display comparison. Record 29 is an empty
test. Prioritize replay of the Commission 02 modal error and E response,
reject stale CSV/MDB results, and investigate SH0408.S3E before another run.
Continue saved-result recall and seek populated 706 fields. Desktop pilots
still need integration into the installed MCP workflow.
