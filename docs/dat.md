# FLEX DAT recovery and database checks

See [calculated perspectives](perspectives.md) for optional volume, area and number tables and plots.

The supported format is the observed **637-line en-US dry Sync 12.2.0** layout.
The archived FLEX Version 12 Software Operations Manual SW0007, Appendix A
(pp. 381–386), describes the field groups. Use the observed offsets in
`psa_translator/dat.py` for this version. Bounds are inclusive. Other benches,
versions, languages and array lengths need separate fixtures.

## Retrieve a snapshot

Admin and single-mode users can use the normal CLI or MCP study workflow.
Set PSAT_EXPORT_DIR to a directory of authorized copies. Simulation reads a
synthetic example. Use study_format, validate_studies, run_studies and
study_status as for [database reads](mdb.md).

1. Search with `{"find":{"kind":"dat_search","match":"coffee","limit":10}}`.
   Omit match to browse. Optional from_date and to_date are inclusive local
   dates (YYYY-MM-DD). Continue with next_offset. Check search_complete and
   skipped_count. A matching file represents one snapshot. The same acquisition
   can appear in multiple files, sometimes with different calculations.
2. Use `dat_result` with the exact source basename and sha256 of one match.
   A changed file requires a new search. The original record can be null.
   Do not infer an MDB filename or join by record number alone.
3. Set channels=true for 72 native volume percentages and 50 standard size
   edges in µm. These are separate arrays. The saved distribution describes
   the percentiles and peak summary. A Number or Area result still has an
   underlying volume array. No conversion to display percentages is implied.
4. Set detectors=true for 87 set-zero and 87 run flux readings. These are
   detector signals, distinct from the size distribution. The same option
   works on database_result where the arrays exist. Use the returned array
   lengths for older databases.

DAT includes graphic mean Mz, kurtosis Kg, graphic standard deviation gSD
and skew Ski. Diagnostics include transmission, loading factor, CS, bench
status, RMS residual, laser readings, central beam monitor power and local
set-zero time. Multiply rms_residual_fraction by 100 for percent. Do not
infer analyzer readiness, physical laser power units or live SOP from stored
values. Times have no time zone. Security fields, embedded paths and opaque
imaging payloads are excluded. Source files are never edited.

## Reproduce the comparison

From the checkout with the [MDB dependencies](mdb.md) available, pass a DAT
folder and one or more MDB folders. Include the separate service backup to
reproduce the December 18 comparison. The script reads all supported records,
even if the shell has PSAT_MODE=sim. Use only authorized local copies.

```sh
.venv/bin/python tools/audit_dat.py "$EXPORT_DIR" "$MDB_DIR" "$BACKUP_DIR"
```

The default report contains aggregate counts. Add --details for local filenames
and hashes or --recover followed by a new JSON path to save unmatched records,
including sample identifiers and both detector arrays. Keep that file private.
The audit fails on unsupported input so a partial read cannot count as a match.

Match on acquisition wall time truncated to seconds and both complete detector
arrays with absolute and relative tolerance 1e-12. Only then compare labels,
SOP, particle, common settings, diagnostics, 72 native values, three means,
SD, distribution, percentiles and peaks. Each field count allows any matching
candidate from either snapshot. The all-checks count requires one candidate
passing every check, including record number. Two snapshot copies need not
represent separate acquisitions.

## December 18 offline evidence

| Check | Count |
|---|---:|
| DAT files (Volume / Number / Area) | 382 (354 / 23 / 5) |
| Distinct run flux arrays | 373 |
| Matches to top-level MDB copies alone | 352 |
| Matches using both folders | 373 files, 364 distinct run arrays |
| Agreement on identifiers, SOP, particle, compared settings, diagnostics, MV/MA/MN and native volume | 373 |
| Agreement on distribution, SD, percentiles and peaks together | 369 |
| At least one candidate passing every check, including original ID | 367 |
| No matching acquisition in either folder | 9 |

Four files lacked a matching stored perspective. Preserve their calculations
separately. Three matched files had no usable original ID. Three others had
multiple candidate database basenames for that ID. These categories overlap.
The 382 files all use 72 native entries and 50 edges. None validates the
legacy 70-entry grid.

A separate comparison matched 65 PDF pages by record and MV, MA and MN.
Transmission, loading, RMS percent, Mz, Kg and graphic standard deviation
agreed to displayed precision on all 65. Ski agreed on all 43 where extracted.
Eight unmatched DATs from May 10, 2026 had no original record number. Each
had one PDF candidate with matching means, loading, transmission and RMS.
The remaining February 28, 2026 file had no equivalent PDF match in the
checked reports. All nine had distinct run traces. Missing matches only
describe the copies examined.
