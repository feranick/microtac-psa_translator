# FLEX desktop commissioning

[Live inventory](flex-controls.csv) · [Candidate events](flex-events.csv) ·
[Evidence](../tests/data/commissioning-2026-12-21.json) ·
[Tests U1–U3](../TESTING.md) · [Serial protocol](flex_remote_control.md)

December 21, 2026. FLEX 12.2.0.0, Sync, 2R DRY TURBO, English RDP desktop.
The scripts are checkout commissioning tools. No new installed MCP operation,
startup task or profile change. Keep the operator present. Confirm idle and
exclusive control independently. The **No Setzero** label is a baseline
check for this session, not an idle or sample sensor.

## What the inventory means

The 107 rows distinguish tested actions, readbacks and discovery only.
A link that changes between Enable and Disable has two recorded labels.
Some rows are indicators, report shortcuts or unnamed icons. These are
not 107 tested commands. The first scan showed only three windows and
90 panes. Native window captions identified the modal dialog and the
status labels. Microsoft Active Accessibility (MSAA) exposed the topic
links including their parents. The MSAA state alone was misleading.

| Panel | Independent observations |
|---|---|
| Application | Seven of 18 links visible. Database offers Open Database for Recall, Change Database and Create New Database. Only the first is a recall candidate. |
| Sample Measurement | Setzero and Auto-Sequence visible. SOP has Measurement SOP, Edit Identifiers, Remote Schedule Setup and Show SOP. Zeta Info was tree only. The initial save option was Automatically Save. Auto-align, auto-export and auto-print were checked. Print Average Only was unchecked. |
| TurboSync Control | HOME, Stop, Start and Auto-Clean plus an unchecked Enable TurboSync Auto-Clean. Inspected panel only. |
| Tools | 34 link objects including 14 under Service and three under Data Emulation. Eleven visible on the expanded Tools page, three grayed. Even hidden links reported state zero. Remote Schedule Setup is separate from Remote Control. |

The **Measurement SOP** topic link has role 30 and default action Click
under the SOP page (role 37). Ignore the SOP report shortcut. Read **Base SOP**
and **User Modified** from the unique aligned labels inside the dialog.
Close only its native Close button. The four unnamed icons remain unassigned.

**Remote Control** is a desired state. With Tools displayed, Disable Remote
Control plus one visible Remote Control Active label means on. Enable Remote
Control plus no such label means off on the verified live display. Refuse
duplicates, contradictory signals, a blocked window or a foreground change.
A matching request sends nothing. Check again after a change. If uncertain,
inspect FLEX manually before another action. Serial R releases local control
and must never be used to toggle Remote Control or recover automatically.

## Reproduction

Use Windows PowerShell in the operator's interactive desktop. Keep both
scripts together. Use a fresh PowerShell process and a new local evidence
path for each call. The raw JSON may contain database paths or sample data.
Keep it and the optional panel PNG on the PC. Start with a read-only capture.

```powershell
powershell.exe -NoProfile -File .\tools\inventory_flex.ps1 -OutputPath "$env:TEMP\idle.json" -CaptureNavigation
powershell.exe -NoProfile -File .\tools\flex_desktop.ps1 -Action Inspect -OutputPath "$env:TEMP\state.json"
```

On this reviewed layout, use **Application**, **TurboPanel**, **Measurement**
or **Tools** for navigation. Supply -ReferencePane with the commissioned
D05.json.png for the first, second and fourth targets or D10.json.png for
Measurement. These tabs are owner-drawn. The helper checks a pinned image
hash, 253 by 804 or 805 panel geometry, bottom-aligned target strip pixels, hit test and foreground,
then verifies a destination-specific control. Use only from another tab.
On layout or version changes repeat visual commissioning before updating
references. These captures are intentionally absent from Git.

On Sample Measurement use **OpenSop** or **CloseSop**. In Tools use
**RemoteOn** or **RemoteOff** with operator approval. Keep Tools open
while off. Navigation currently requires the active baseline. If remote
is off on another panel, select Tools manually. No command selects an SOP,
starts acquisition or writes a serial opcode. Exit 0 requires a successful
check. Exit 2 means postconditions failed and a click may already have
occurred. An exception can also leave the result unknown. Preserve the
.before and .err evidence and inspect the desktop.

## Remaining coverage

The [field index](flex-fields.csv) records 3,275 declared WinForms and
ComponentOne fields in 97 owning types, grouped by exact type. These include
646 buttons, 191 menu items, 140 checkboxes, 73 tab pages and noninteractive
objects such as labels, timers and tooltips. A declaration does not establish
availability, permission or behavior. Dynamic items and other custom types
may be absent. SOP Options alone declares 280 fields including 16 tab pages
across configurations. Measurement SOP declares six buttons. Close and
Options have display captions. Save, Delete, Import and Export are candidates
for the four unlabeled icons. Never assign them by position alone.

The [metadata index](flex-events.csv) groups 1,407 event names by owner,
candidate and event across 96 types. It includes service and other models.
Some handlers cover many links, while multiple events may belong to one
widget. Treat these only as discovery leads. Reproduce from an offline
copy of the matching executable with .NET 10 and a new output file.

```sh
dotnet run --file tools/flex_events.cs -- /path/to/FLEXUserInterface.exe /tmp/flex-events.csv /tmp/flex-fields.csv
```

Next capture SOP Options tabs and Cancel with an independently recorded
settings baseline, then recall a record from a database copy and inventory
its report, export and graph controls. Recheck navigation at another DPI
and session. Exercise ambiguous targets and interrupted state changes in
simulation. Keep actual feeder, laser, service, calibration, persistent
writes and deletion separate from discovery. No general click interface.
