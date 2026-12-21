# Measurement SOP Options on the Sync dry display

U4, December 21, 2026. FLEX 12.2.0.0, 2R DRY TURBO. The active chooser
read CAFFE and User Modified YES before and after. [Sanitized settings and
evidence](../tests/data/sop-options-2026-12-21.json) omit identifier text
and the local list of particle presets.

## What changed

In the copied config.mdb, bench 14 LAST USED (4) names CAFFE (7) as its
previous setup. Of 109 compared fields including two ten-element arrays,
only Title, Sample ID 1 and Sample ID 2 differed. The three active values
agree with the identifier writes from the December 16 coffee run. Notes
are unchanged. This accounts for the observed differences. We did not
edit fields to test the exact rule behind the modified flag.

Both saved and displayed setups use **GLASS**. The separate coffee grounds
preset was available but unselected. In the same database COFFEE and
COFFEE_MYSTERY both reference coffee grounds with refractive index 1.51
and different transparency and shape codes (0, 0 versus 1, 1 for CAFFE).
Neither alternate SOP was loaded. Verify the intended optical settings
with the operator before using this setup for coffee. The database also
contains inactive or shared parameters, including carrier and SDC records.
These do not establish that a wet setup is active.

## All pages available in this configuration

Six top-level tabs, with four nested pages under Analysis. All seven
combos were enumerated without selecting another item.

| Page | Readback and options |
|---|---|
| Identifiers | Title, Sample IDs 1 and 2, Notes. All four read directly. |
| Timing | Setzero 10 s, run 40 s, one run. Dry Multi-Scan unchecked, count 3. |
| Analysis / Particle Information | Saved particle and new particle name both GLASS. Refractive index 1.51. Transparent, Spherical. Preset list has a blank plus 16 names. Transparency choices Absorbing, Transparent, Reflecting, Custom. Shape choices Spherical, Irregular. |
| Analysis / Analysis Options | Mode SYNC only. Filter Enabled Standard. Alternatives Disabled and Enabled Broad. |
| Analysis / Advanced Analysis | Efficiency and Function shifts both 0 (displayed range −4 to 4). Spherical/Transparent and All Other gains both 2. Minimum channel drop 0. FLEX warns against changing these without technical support. |
| Analysis / Sample Loading | User-defined transmission limits unchecked. High and low both 0. Fraction scale with 1.0 equal to 100%. |
| Perspective | Standard, Volume, fixed edges 1408 and 0.243 µm, residuals unchecked. Other progression choices Geom 8 Root, Geom 4 Root, Geom 2 Root, Tyler Mesh, US Mesh. Other distributions Number and Area. Percentiles 10 through 90 by tens plus 95. All ten Size % (µm) cells blank. |
| TurboSync | Dispersion and suction each displayed 0.0 psi and 0 kPa. These are dialog readings, not pressure measurements. |
| Auxiliary | Three blank user calculation slots and a blank data tolerance filename. Both list boxes empty. |

The tab survey returns 39 values or counts directly, plus the two grids by
reviewed image reference. Seven lists of choices accompany selected values.
The grid windows exposed no accessible cell values. The Perspective image
was read visually, matched to the ordered database arrays and was identical
after reopening. Blank Size % cells corresponded to stored zeros here.
The offline reader refuses a different image pending review. It cannot
read arbitrary new grid values. The UI also displayed particle management
icons, help, default, clear, add/remove, OK and Cancel. Only Cancel was
exercised among these buttons. No editing, loading, applying, defaulting or
saving was tested. The previous selection highlight can change with focus.

## Repeat without applying changes

1. Confirm the operator's idle baseline, the current screen and the
   [desktop prerequisites](flex-controls.md). Take an offline copy of
   Config/config.mdb. Keep raw files private. Run OpenSop and verify CAFFE
   and the modified flag before opening Options.
2. In separate Windows PowerShell processes on the same desktop run
   tools/sop_options.ps1 with -Action Open, then Survey, then Cancel.
   Supply -OutputPath with a fresh absolute JSON filename each time.
   Keep inventory_flex.ps1 alongside the script. Open is scoped to the
   observed CAFFE/YES chooser. Survey uses the tab's accessible Switch
   action and checks its native index, returning to the initial page.
   Cancel requires the foreground SOP Options dialog and a unique enabled
   Cancel. Inspect the live dialog after any exception before continuing.
3. Check the chooser, copy the configuration again, repeat the cycle and
   compare surveys. Use CloseSop and confirm the original live screen.
   Compare database bytes at every stage. A matching database alone cannot
   verify the unsaved dialog state.

For example, on the offline analysis computer with the two survey manifests,
their sibling JSON and PNG captures and a local mdb-reader 3.2.2 installation:

```sh
python tools/audit_sop.py O06.json O09.json
python tools/audit_sop.py O06.json
NODE_PATH=.venv/mdb/node_modules node tools/compare_sop.cjs config-copy.mdb CAFFE
```

One survey prints private values. Two print comparison results only.
The parser is scoped to the observed control layout. The MDB tool resolves
particle, carrier, SDC and perspective array references before comparing
values. LAST USED is persisted history and must be corroborated with
the current display. Neither tool updates the database or contacts FLEX.

## Coffee method comparison and live readback

December 21, bench 14. Pass a second saved name after the first to
tools/compare_sop.cjs to compare saved definitions. The output's last
column then refers to that second name. Compare all 109 fields after
resolving linked records. Disregard each method's own previous-name field
when comparing settings. COFFEE and COFFEE_MYSTERY had identical defaults
and measurement fields. CAFFE differed from COFFEE in title, sample ID 1,
particle preset, shape and transparency. The live COFFEE survey confirmed
coffee grounds, Irregular and Absorbing. FLEX hid the refractive index
label and editor in this configuration. Treat the stored 1.51 as metadata
only. All other settings pages agreed with CAFFE outside Identifiers and
Particle Information. COFFEE_MYSTERY was compared offline only.

The dry survey helper accepts -Base COFFEE with -Modified NO or YES.
The W2 pilot load_coffee.ps1 is limited to this approved CAFFE-to-COFFEE
transition. Request and Confirm are separate. Independently review the
existing changes, target and exact question first. The W1 pilot coffee_ids.py
requires an independently verified endpoint, idle screen, closed dialogs and
operator-approved text. The 30-character guard on all three fields is a
pilot limit. Check actual field length support before expanding it.
No installed MCP writer was added. Use live readback after each operation.
