# FLEX Remote Control: what psat found (2026-12-15)

FLEX 12.2.0 has an RS-232 **Remote Control** mode: "All Microtrac analyzers can be operated from a remote PC
connected to the PC running FLEX via an RS-232 connection" (FLEX User Manual, SW0007, 18-Aug-2023, p. 19). Its
details are in a separate Microtrac document, "Microtrac FLEX Remote Control", which is **not** among the 44 manuals
installed with FLEX (`C:\Microtrac\FLEX 12.2.0\Manuals`). Until Microtrac sends it, this page is what psat knows,
from the manual's configuration pages and from reading how FLEX 12.2.0's own program
(`FLEXUserInterface.exe`, `FlexMain.ActivateRemoteControl`, `SerialPortRemote_DataReceived`,
`RemoteProcessRecievedData`, `RemoteGetRequestedData`) handles the port. Nothing of Microtrac's is copied into psat;
every line below is to be checked at the instrument (planning.md section 3) and against Microtrac's document.

## Setting it up in FLEX

- **Configuration > Hardware Configuration > Remote Control tab**: the COM port FLEX listens on (`COM<n>`), the baud
  rate (9600, 19200 or 115200; 8 data bits, no parity, 1 stop bit), and the delimiter of the data it returns
  (CR LF, space, or user defined).
- **Tools > Enable Remote Control**: configuring does not enable it; this menu item does (and disables it again).
  While enabled, FLEX's data display shows "Remote Control Active" and its inactivity timer is off.
- FLEX processes commands only while its **live measurement** display is open (an analyzer opened from Open Analyzer).
  Otherwise every command is answered `D`.

## How a command travels

- The controlling side writes one ASCII opcode followed by its argument bytes, with no terminator.
  Table selectors are **binary**. For example, the loading factor request is `37 01` in hex.
- FLEX waits about 2 s after the first byte, reads every byte waiting, and runs the command on its window's thread
  (as if a person had clicked it).
- It answers with one byte: `K` done, `N` not done (unknown command, a set-zero with a high background...),
  `L` local control (below), `E` an error (FLEX also logs it and shows a message box), `D` not in live
  measurement. Data requests answer `K` followed by the data.
- One command at a time: send the next only after the answer.

## Local control comes first

Every button a person presses in FLEX's measurement panel (Run, Set Zero, Sample Loading, the SDC's Fill, Drain,
Flow, Ultrasonic, Dilute, the dry feeder's, Run Auto Sequence) and its menu set FLEX's local-control flag. From then
on every remote command is answered `L` and not run, until the controlling side sends `R` (which clears the flag and
answers `K`). Enabling remote control, or a command arriving outside live measurement, clears it too.

For psat: `L` means a person is working at FLEX. psat reports it and stops; it never sends `R` on its own. `R` takes
the instrument back from that person, so it is a go-ahead question of its own.

## The commands (FLEX 12.2.0)

| Bytes | What FLEX does | Answer |
|---|---|---|
| `1` | nothing (a check that FLEX is listening) | `K` |
| `0` + text | sets the measurement's **Title** (the bytes after the command, up to 30, trimmed) | `K` |
| `8` + text | sets **Sample ID 1** | `K` |
| `9` + text | sets **Sample ID 2** | `K` |
| `3` | **Set Zero** (background) | `K`; `N` if the background is high |
| `4` | **Run**: a measurement with the current measurement SOP (with its auto-sequence and sample-loading checks if the SOP has them) | Observed `S` during collection, then `s` after export or `E` after a calculation error. Verify independently |
| `:` | **Sample Loading** | `K` |
| `2` + c | the Sample Delivery Controller: `;` Fill, `<` Drain, `=` Dilute, `>` Rinse, `?` Ultrasonic, `@` Flow on, `A` Flow off | `K` |
| `5` | background check (Nanotrac benches only) | `K` |
| `6` + nn | loads autosampler set-up nn (NAS 35 or MAC 26) | `K` |
| `7` + one binary selector | returns data from the current measurement's display (below) | `K` + delimiter + fields |
| `R` | ends local control | `K` |
| anything else | nothing | `N` |

Live observation on 2026-12-16: Set Zero (`3`) returned only `K` after 39.023 seconds,
consistent with FLEX acknowledging after Set Zero completes. A ground-coffee Run (`4`) returned
undocumented `S` after 43.436 seconds while Data Collection Status was still running. The
sequence later completed successfully. The pilot closed COM5 after `S`. No byte was pending
when the port was reopened, so a later reply remains possible. Treat `S` as intermediate and wait for the matching
export/database record (or equivalent UI completion), without retrying the command.

### Display requests on Sync

The three-digit labels in the probe and [inventory](commands.json) are mnemonics.
FLEX converts each argument byte to a decimal string. Sending ASCII `701` supplies
48 and 49, which concatenate to 4849 and produced `N`. Send the two bytes in the hex
column together. With CR LF configured, successful reads returned `K\r\n` and a
CR LF after every numeric field. See the [captured frames](../psa_translator/sim/sync_display.json).

| Label | Hex | Observed layout on coffee record 27 |
|---|---|---|
| 701 | 37 01 | Loading factor 0.1815, matching the HTML report |
| 702 | 37 02 | Summary row 2, MV 412.7 µm |
| 703 | 37 03 | Summary row 4, MA 223.0 µm |
| 704 | 37 04 | Summary row 3, MN 67.14 µm |
| 705 | 37 05 | Ten percentile and diameter pairs |
| 706 | 37 06 | Size Percent table, ten zero pairs with all slots blank in FLEX |
| 707 | 37 07 | Six diameter, volume percent and width triples, last three zero-padded |
| 708 | 37 08 | 50 triples of size in µm, channel percent and percent passing |
| 709 | 37 09 | Zeta fields in the FLEX handler. Excluded from the Sync probe. |

These are display positions. A changed view or another bench can return different values.
The frames contain no record ID. Check a second result before generalizing and use the
identified export for historical data. Never treat 706's blank slots as a distribution.

The `display_result` study uses only the link check and 701–708. It checks the probe
endpoint against the profile, then validates each reply before sending another request.
These reads are sequential. A change of display mid-request can mix different results.
The separate `current_sop` study reads the open desktop chooser without serial traffic.

## Results, whole: Auto-Export

FLEX writes every measurement to its database (Access `.MDB`, in `C:\Microtrac\FLEX 12.2.0\Databases`) and, with
**Auto-Export** on, also to a file. On this PC Auto-Export is on: `C:\Microtrac\FLEX 12.2.0\ExportData`, base name
`MTData`, one uniquely named CSV per measurement. The live coffee run produced
`MTData_16_12_2026_12_41_15.csv`, containing identifiers, summary values, percentiles, peaks and the full channel
distribution. That file, not the `7` requests, is a study's result. FLEX also generated graph JPEG and information
HTML artifacts. Export extension/format is configuration-dependent; do not assume `.DAT`.

## Reaching the port from psat

FLEX and psat run on the same PC. Use a dedicated null-modem pair for Remote Control. Reserve the existing
instrument ports: the initial service archive used COM1 for the analyzer and COM2 for the ASVR;
the live PSA PC identifies a Microtrac Sync analyzer on COM3 (2026-12-16).
The [SerialLoom pilot](serialloom.md) checks a virtual pair
with Secure Boot enabled, then asks FLEX for a single acknowledgement from the desktop and over SSH.

### December 21 Run observation

The [A2 trace](commissioning.md#december-21-supervised-coffee-measurement)
showed S then lowercase s on one open port, with the export between them.
Preserve case. Check matching record and completed UI independently.

Both empty runs also returned S during collection. One then returned s after
a saved export and the other E after a modal error was acknowledged. Monitor
the desktop for blocking dialogs. Do not automatically dismiss them or
treat an older export as evidence of success.
