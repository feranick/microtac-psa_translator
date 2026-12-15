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

- The controlling side writes one command: an ASCII command byte, then its argument bytes, with no terminator.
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
| `4` | **Run**: a measurement with the current measurement SOP (with its auto-sequence and sample-loading checks if the SOP has them) | `K` |
| `:` | **Sample Loading** | `K` |
| `2` + c | the Sample Delivery Controller: `;` Fill, `<` Drain, `=` Dilute, `>` Rinse, `?` Ultrasonic, `@` Flow on, `A` Flow off | `K` |
| `5` | background check (Nanotrac benches only) | `K` |
| `6` + nn | loads autosampler set-up nn (NAS 35 or MAC 26) | `K` |
| `7` + nn | returns data from the current measurement's display (below) | `K` + data |
| `R` | ends local control | `K` |
| anything else | nothing | `N` |

When `K` arrives for Set Zero, Run or Sample Loading (whether FLEX answers before or after the measurement ends) is
the first thing to check at the instrument.

### Data requests, `7` + nn (two digits)

The values come from the tables FLEX shows for the current measurement, as text, separated by the configured
delimiter:

| nn | What |
|---|---|
| 01 | the loading factor (and Dv on a Nanotrac) |
| 02, 03, 04 | values from the summary table (rows 2, 4, 3: which statistics, to be read at the PC) |
| 05 | the percentiles table |
| 06 | the size / % passing table |
| 07 | the peaks table |
| 08, 09 | further tables (to be read at the PC) |

## Results, whole: Auto-Export

FLEX writes every measurement to its database (Access `.MDB`, in `C:\Microtrac\FLEX 12.2.0\Databases`) and, with
**Auto-Export** on, also to a file. On this PC Auto-Export is on: `C:\Microtrac\FLEX 12.2.0\ExportData`, base name
`MTData`, one uniquely named file per measurement (`MTData_<d>_<m>_<yyyy>_<hh>_<mm>_<ss>.DAT`). The "Importable"
format holds everything the database holds for a measurement, set-up and raw data (FLEX User Manual, Appendix A,
and Appendix B for using it with a LIMS). That file, not the `7` requests, is a study's result.

## Reaching the port from psat

FLEX and psat run on the same PC, so the two ends need a serial link between two of its ports: a virtual null-modem
pair (com0com, for example: FLEX on one port, psat on the other), or two USB-serial adapters and a null-modem cable.
The analyzer itself uses COM1 (`bench_com_port` 1); COM2 is set for the ASVR. A serial port is not tied to a desktop
session, so psat's side should work over SSH too (to be tried: planning.md).
