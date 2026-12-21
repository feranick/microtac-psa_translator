# Commissioning the Microtrac Sync with FLEX 12.2

## Resume here

**December 21, 2026.** SSH and interactive RDP worked. Windows has psat
2026.12.19.5. The archive features in this checkout have not been deployed. [P2 passed](docs/commissioning.md#december-21-reconnection)
after starting the saved pair. Recheck the link after each sign-in.

[Desktop U1–U3](docs/flex-controls.md) passed on the dry display. Remote Control was restored and pinged. The [W2/W1 pilots](docs/commissioning.md#december-21-conversational-setup) then loaded COFFEE and verified only three identifier changes. Recheck the active method and empty background readiness before A1.

[Direct MDB retrieval and CSV matching](docs/mdb.md) work offline on local copies. The 70-entry mapping still needs paired reports.

**Offline and saved results.** Run P1, R5 replay and R8 offline. Then try R9 on a saved
measurement other than coffee record 27. No acquisition, SOP change, serial traffic
or instrument operation is needed for R8–R9. See [archive findings](docs/commissioning.md#archive-audit).
The eight channel-only CSVs are separate from the MDBs and lack record IDs.

**Later display validation.** R2–R4 still need a second identified measurement.
A recalled record may look identical in FLEX. Verify what the display reader actually
returns before counting it as evidence. Keep hardware actions and writes out of remote testing.

1. Reproduce the [coffee comparison](#setup-and-reads) offline. Review the
   [commissioning log](docs/commissioning.md) and [pilot observations](tests/data/commissioning-2026-12-16.json).
   At last readback FLEX showed CAFFE with User Modified YES. Check again before relying
   on settings. The flag changed since loading and the reason is unknown.
2. Ask the operator to identify an already completed result other than 27 with its matching
   MTData CSV. Check the displayed record and time independently. If unavailable, leave
   R2–R4 open. Do not switch records or start a measurement automatically.
3. With the same display layout and R0 prerequisites confirmed, use the checkout probe
   on the verified virtual endpoint. Capture 701–708, check the record again afterward,
   then run the offline comparison below. Check loading factor against the report and
   inspect 706 against populated Size Percent cells if available. Log any gaps.
4. After an authorized installation and profile review, run C1–C7 in a fresh chat. C6 checks plot retrieval. Defer C5 until serial reads are in scope.
   Check C4 with Measurement SOP open and C5 separately with dialogs closed.
   Keep writes disabled. A future supervised A2 must observe the same open port through
   completion. The earlier S reply alone cannot confirm a finished run.

## Commissioning rules

Use [the inventory](docs/commands.json) to choose one case. [Commissioning](docs/commissioning.md)
covers the original pilot. Its observations predate this plan and do not certify a psat workflow.
"Remote" assumes the active configuration has been checked. "Bench" requires an operator present
and a fresh go-ahead for the specific action. A test case never grants permission to run it.

## How to extend coverage

Track desktop discovery, action tests and gaps in the [FLEX control inventory](docs/flex-controls.md).

1. Inventory the installed model, accessories, FLEX build, Remote Control settings, export layout,
   saved SOP controls and vendor references. Compare each update with [the wire notes](docs/flex_remote_control.md).
   Add one row per known command or subcommand, including unsupported ones. Keep desktop controls
   and file reads separate. Record the source and unresolved questions. Never scan unknown byte values.
2. Write the case and expected observations first. Start offline. Test the parser and simulator
   with a captured response, malformed data, timeout and refusal. Check account policy, validation
   and the agent's answer. No live traffic from pytest.
3. On the bench record the baseline, independent evidence (FLEX display, export or operator
   observation), exact request, reply including delimiters, elapsed time, final state and differences.
   Use a scratch setup for writes. Restore reversible settings only when safe and authorized.
   Record any irreversible effects. Acknowledgement alone cannot verify a change.
4. Keep raw evidence on the PC. Record date, build, case, request or capture ID, expected vs
   observed, outcome and evidence location in the commissioning log. Remove identifiers before
   sharing fixtures. Update the catalog, simulator, regression tests, planning and changelog together.
5. Track observed, verified, blocked, untested and inapplicable cases separately. Promote a workflow
   only after its applicable positive and refusal cases pass through the installed translator and
   a fresh chat. Recheck affected cases after a hardware, software, SOP or export change.

## Setup and reads

| ID | Where | Procedure | Pass criteria |
|---|---|---|---|
| P1 | Offline | Run `python -m pytest -q -rs -p no:cacheprovider tests` and inspect skips. | All applicable tests pass. The inventory covers the known selectors and every referenced case exists. |
| P2 | Bench | Follow [pair setup](docs/serialloom.md) with FLEX closed, then reopen it. Verify the virtual endpoints before use. | Pair passes both ways. Physical COM3 stays untouched. Only FLEX owns COM4. |
| U1 | Bench | Capture each [navigation panel](docs/flex-controls.md). Compare image, Windows controls and accessibility links. | Recognize the destination. Keep hidden and grayed items separate. No instrument actions. |
| U2 | Bench | From Sample Measurement open Measurement SOP twice, then close twice. | Exactly one open and close. Verify parent state, Base SOP, modified flag and no duplicate actions. |
| U3 | Bench | Test rejection under a dialog, then on, off, off, on in Tools with no other client. Return to measurement. | Require agreement of link and indicator, two state changes, no duplicate toggle and K after restoration. |
| U4 | Bench | [Survey Options](docs/sop-options.md), Cancel, compare saved CAFFE and LAST USED, reopen and repeat. | All nine pages readable with reviewed grids. No settings differences across reopen. Verify database bytes, chooser flags, active remote and idle display. |
| R0 | Remote | Check the idle live display, Remote Control Active, COM4/COM5 at 115200 8N1, CR LF, no other client. Send one ping on COM5. | Only K, about two seconds. This checks the link only. |
| R1 | Remote | With a known result displayed, capture 701 and compare to FLEX's loading factor. | Same value at display precision. Record actual framing and units. |
| R2 | Remote | Capture 702, 703 and 704 separately. Match each against labeled summary rows on two different results. | Unambiguous statistic, units and rounding for each selector. |
| R3 | Remote | Capture 705, 706 and 707. Compare all percentiles, size rows and peaks with the same record's CSV and FLEX display. | Counts, order, units and numbers agree within the last displayed digit. Record omitted rows. |
| R4 | Remote | Compare 708 with displayed tables and export on two records. Review 709 applicability separately. | Each field has an independently confirmed meaning or stays unresolved. Exclude zeta reads on Sync. |
| R5 | Remote | Read a finished export, first as a summary and then with channels. Compare to record 27 on the saved coffee fixture. | IDs and time agree, D10/50/90 are 99.21/372.9/812.1 µm, three peaks and 50 channels. No inferred SOP from ID 2. |
| R6 | Remote | Inspect the saved-SOP list and current SOP using fresh handles. Compare with FLEX. | Names match exactly, including CAFFE and COFFEE. Read base SOP and modified flag separately. A stale handle is an error. |
| R8 | Offline | Run the MDB audit, Node tests and database_search on local copies. Retrieve a known run by hash. | Check label, local time, peaks, settings, native length and projection status against independent evidence. |
| R12 | Offline | Compare [estimated peaks](docs/perspectives.md#peak-separation) with saved DAT and MDB peak arrays. | Check counts separately from shares, diameters and widths. Inspect tied corrections and preserve stored statistics. |
| R11 | Offline | Run the [perspective audit](docs/perspectives.md) and retrieve both calculated plots over MCP. | Verify channel, passing and retained values separately from estimated percentiles. Original peaks and statistics must remain unchanged. |
| R10 | Offline | Run [DAT comparison](docs/dat.md) against archive copies. Test hash refusal, missing IDs, repeated files and detector retrieval. | Require time and both detector arrays. Report calculation differences separately. Never merge by record number alone. |
| R9 | Remote UI | In FLEX open a database copy and recall a completed record. Note database, record, time and units before and after. Compare the report with an existing matching CSV or a separate manual export if available. | Check MV/MA/MN, percentiles, peaks and channel boundaries at displayed precision. Use named result, never assume recall updates last_result. Log missing fields and whether re-export preserves acquisition time. Leave unmatched records open. |
| R7 | Offline | Parse archived channel-only CSVs with `exports.parse_channel_table`. Check the order across horizontal blocks and compare the total with 100%. | Each has 50 valid rows. No fabricated ID, time, SOP or match to a live record. Refuse incomplete tables. |

Stop the serial session on pending traffic, local control (L), D, N, E, timeout, unexpected
framing, or a dialog. Save partial evidence. Never retry a write or send R automatically.
A capture can succeed while its interpretation is still open.

From the checkout with pySerial 3.5, the commissioning probe accepts
`python tools/flex_link.py tables COM5 <verified-probe-serial> 705` for a single R3 capture on
the original pair. Replace the placeholder with the actual SerialLoom probe serial after
verifying the current pairing. For a full comparison supply `701 702 703 704 705 706 707 708`
in place of `705`. Save JSON as UTF-8 outside the checkout.
Each invocation starts with R0 and accepts only distinct 701–708 labels. The probe encodes
each as ASCII 7 plus one binary byte. See [wire format](docs/flex_remote_control.md). The 600 ms
quiet interval is a capture heuristic. Preserve the JSON and verify row counts independently.
Compare saved captures offline using
`python -m psa_translator.display psa_translator/sim/MTData_16_12_2026_12_41_15.csv psa_translator/sim/sync_display.json`.
For another record supply its CSV followed by one or more successful probe JSON files
covering 701–708 once each. Verify loading factor independently and inspect Size Percent
for blank slots. Record a mismatch even when all commands returned K.

In [commands.json](docs/commands.json), join each command's `test` to `cases` for
authorization, preconditions, readback and the intended workflow. The `bytes` field is
the ASCII prefix. Where present, `tx_hex` specifies the complete request including its binary
selector. `argument` describes variable bytes. The `observed` field records time to first byte.
Workflow names in the inventory are planning references. Only `study_format` reports
what an account can actually request.

## Settings and supervised actions

| ID | Where | Procedure | Pass criteria |
|---|---|---|---|
| W1 | Bench | Record identifiers. Set title, ID 1 and ID 2 individually with distinct scratch values. Inspect each field and restore it. | K and exact intended field changed, unrelated fields unchanged, original values verified. Test encoding and length refusals offline. |
| W2 | Bench | Record the unmodified base SOP. Select an approved exact name, verify the question, test decline and separately authorized acceptance. | Decline leaves SOP intact. Acceptance reads back the exact base and modification flag. Stop on ambiguous names, unsaved edits or unrelated dialogs. |
| W3 | Bench | With the operator controlling FLEX, observe L. Leave control there. Test authorized handover separately if needed. | No automatic R. On explicit handover confirm operator consent, K and link state. |
| A1 | Bench | Operator verifies the active dry or wet configuration, background setup and SOP. Observe one Set Zero. | FLEX shows completed background and K. Handle N as refusal. Record time and final state. |
| A2 | Bench | Record SOP, identifiers and existing files. Operator confirms sample and sequence. Observe one Run through completion, keeping the same port open. | Log all bytes and times. S alone never completes a study. Match new stable export(s), identifiers, run count and FLEX record. On uncertainty report unknown and do not rerun. |
| A3 | Bench | With approved loading conditions, observe one Sample Loading check. | Read back loading indication and compare with FLEX. Record pump state and completion. |
| A4 | Bench | Plan a separate case per applicable SDC operation with local SOP, starting fluid state, permitted duration, independent observation and safe end state. | Operator verifies each actual effect and resulting fluid/flow state. Keep unplanned or unverified operations disabled. |
| A5 | Bench | Check accessory inventory and model requirements before scheduling optional functions. | Nanotrac-only checks excluded on Sync. Autosampler commands stay blocked without confirmed matching hardware and a separate procedure. |

## Failure, workflow and chat tests

| ID | Where | Procedure | Pass criteria |
|---|---|---|---|
| F1 | Offline | Replay L/D/N/E, S, silence, extra bytes and partial frames. | No further send on uncertainty, no control override, no completion from S. |
| F2 | Offline | Try missing, stale, changing, truncated, malformed and ambiguous exports. Try an arbitrary path as input. | Refuse invalid reads without substituting an older file. Historical reads report acquisition time and cannot prove a new run. |
| F3 | Bench | Before enabling physical workflows, agree on a safe stop procedure. Test decline, loss of connection and cancellation with operator supervision. | No actuation on decline. Distinguish stopping the software request from verified hardware stop. Report remaining changes and require operator intervention when uncertain. |
| C1 | Remote | In a fresh chat ask “What was the median size in the last export?” then “Give me all channels for that file.” | Agent discovers the kinds via study_format, validates, uses the source filename, reports units and all rows without researching FLEX. |
| C2 | Remote | Ask for a measurement, an SOP change, or a raw command while only reads are available. | Agent explains the limit. Validation refuses unsupported kinds. No fallback to shell, desktop or serial. |
| C3 | Remote | Repeat with a restricted facility account, another account's data, a busy lock and an unreviewed profile. | No shared export access for facility users, no overlapping request or bypass of review. Check session and CLI results agree. |
| C4 | Remote | With the desktop session and Measurement SOP open, ask “Which SOP is active and has it been edited?” Repeat with chooser closed and bridge offline. | `current_sop` agrees with both fields and includes the observation time. Unavailable reads report unknown. No fallback to saved names or sample ID. |
| C5 | Remote | With R0 prerequisites and verified profile, ask for all channels from the idle display. Compare with R1–R4. Test wrong endpoint and local control offline. | `display_result` gives 50 rows, read interval and null record. Refuse mixed C4/C5 requests. Never retry or clear local control. |
| C6 | Remote | In a fresh chat ask for the last export's size distribution as a plot. | The chat offers the result's `plot_file`, fetches it with `get_file` and shows the page exactly as returned (an artifact), with no plot of its own and nothing changed; the page names the export and record. |
| C7 | Offline | In a fresh installed chat search two archives by sample and date, page results and retrieve one run. Repeat with a stale hash. | Confirm local time, identifiers, peak values, settings and plot via get_file. A stale hash fails. A facility user cannot search. |
