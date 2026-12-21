# Direct FLEX retrieval from local MDB copies

See [calculated perspectives](perspectives.md) for optional volume, area and number tables and plots.

## CLI and MCP

The admin and single-user study kinds are `database_search` and `database_result`.
They only read local files. Simulation always uses a bundled synthetic example
with altered identifiers and illustrative settings. Real archives require a reviewed
profile, as for the other instrument-mode studies. The Windows installation has
not been upgraded. Node 24 and mdb-reader 3.2.2 are separate prerequisites.

Configure the environment inherited by psat or psat-mcp. From a development
checkout with the project virtual environment, install the parser once if missing.
MDB_DIR is an absolute folder of authorized local database copies.

```sh
npm install --prefix .venv/mdb --ignore-scripts --no-audit --no-fund mdb-reader@3.2.2
export NODE_PATH="$PWD/.venv/mdb/node_modules"
export PSAT_DATABASE_DIR="$MDB_DIR"
export PSAT_MODE=instrument
.venv/bin/psat run examples/database.json --wait 40
```

Node must be on PATH. The Python reader also checks mdb/node_modules beneath
the active Python prefix if NODE_PATH is unset. On Windows set equivalent environment
variables for the server account. Keep requests and results private as they contain
sample identifiers. No database files or third-party Node dependencies ship in the wheel.

1. Ask `study_format` for both kinds. Use `validate_studies`, `run_studies`
   and, when needed, `study_status`. Check each study's complete flag.
2. Search with a case-insensitive substring in filename, title, IDs, SOP, particle
   or wet carrier. Filter with `"application":"wet"` or `"application":"dry"`. Omit match to browse. Optional database is an exact basename.
   from_date and to_date are inclusive local dates in YYYY-MM-DD form.
   Results sort newest first. Use next_offset with the same filters to page
   (limit 1–25, default 10). Check search_complete and skipped_databases.
   Searches rescan the top level each time, so use stable copies across pages.
   Symlinks are excluded. Files over 128 MiB or failing the 30-second reader
   timeout are skipped during search. A wholly unreadable folder fails.
3. Resolve ambiguous samples before retrieval. Copy database, run_data_id and
   sha256 from the same match into database_result. A stale hash requires
   a new search. Never use a run ID alone to link two sources.
4. Add channels=true for native std_volume_pct and supported reconstructed
   channels. A supported reconstruction produces plot_file even without channels.
   Use get_file on the same request. Check projection.status or projection.reason.
   A missing projection leaves the original record accessible.

Example search request:

```json
{"find":{"kind":"database_search","match":"coffee","limit":5}}
```

## Standalone diagnostics

For the standalone tools set FILE to one MDB path and CSV to a four-block tabular
CSV or a timestamped MTData export, with NODE_PATH as above.

```sh
node tools/mdb_result.cjs "$FILE" list
node tools/mdb_result.cjs "$FILE" 13
.venv/bin/python tools/match_mdb.py "$MDB_DIR" "$CSV"
node --test tests/mdb_result.test.cjs
```

Replace 13 with a listed run_data_id. Use all to retrieve all eligible results.
Identify a result by snapshot SHA-256 plus run_data_id. The same number can
refer to different samples across files. The matcher excludes provisional grids from exact comparisons, accepts multiple CSVs and
returns every exact match on size, channel and passing values. Even a unique
match is a candidate. Confirm database, time and record independently.

## What the reader returns

Join R_GENERAL_DATA, R_S3_CALC and R_PERSPECTIVE by run_data_id. Include
bench_type 14 rows with is_deleted = 0. Report the average flag and stored
MV, MA, MN and SD in µm. Read R_ARRAY_ITEM by array_id in zero-based item_id
order. Pair R_PERSPECTIVE.percentile_id levels with R_S3_CALC.percentile_value_id
diameters. Keep the perspective with the percentiles. Other distribution types
need their own interpretation. R_IDENTIFIERS supplies title, sample1 and sample2. R_SECURITY.acquire_date
contains the local wall clock. Preserve its recorded precision without attaching
a timezone. Only minute precision was checked against reports. The separate
acquire_time string can disagree. R_S3_CALC.peak_sum_num_peaks trims the
mean diameter, volume and width arrays. Width retains the source convention.
R_TIMING provides run and set-zero seconds and run count. R_GENERAL_DATA,
R_PARTICLE, R_CARRIER, R_ANALYSIS and R_S3_CONFIG provide historical setup
fields. Treat numeric codes and s3_raw as stored values, including possible
inactive defaults. The saved SOP and modification flag describe the archived
record only. They cannot establish current settings.

## From native volume to a FLEX table

1. R_S3_CALC.std_vol_id selects standard volume percentages, coarse first.
   In the observed standard progression the nominal upper edge at index i
   is 1408 × 2^(-i/4) µm. Use FLEX's actual rounded labels for comparisons.
2. The perspective determines the span. Four times log2(upper/lower) rounds
   to 50 for 1408 to 0.243 and 64 for 1408 to 0.0215. On the 50-channel
   view indexes 0–49 have labels 1408 through 0.289. The lower boundary
   0.243 is excluded from the passing labels. Do not combine adjacent bins.
3. For 72-entry standard volume passing tables, require zero tail volume.
   Round percentages to hundredths. Apply the difference from 100.00 to
   the largest rounded channel. If the correction needs a tie-break, abstain.
   Passing at index i is 100 minus the corrected percentages **before** i.
   Retained tables instead label the lower edge and sum through i inclusive.
   The tool projects passing tables only.
4. Always preserve native volume. The 70-entry projection is provisional.
   Legacy results use nominal edges and native percentages. Non-volume perspectives
   and nonzero tails have no supported projection. Do not interpret trailing zeros as permanent padding.

## Evidence from December 18, 2026

The 14 top-level local copies yielded 406 calculation rows. The separate
service backup overlaps those copies and was excluded from these counts.

| Native entries | Perspective | Rows | Outcome |
|---|---|---:|---|
| 72 | Standard volume, lower 0.243 | 372 | 371 reconstructed, one ambiguous correction |
| 72 | Other distribution IDs | 18 | Native only |
| 70 | Standard volume, lower 0.243 | 2 | Provisional 50 rows |
| 70 | Standard volume, lower 0.0215 | 14 | Provisional 64 rows |

All eight four-block exports matched every row including both percentages.
Seven had one candidate and one had two. The December 16 record 27 fixture
had none. The matching archived CSVs lack IDs.

Of 31 PDF tables linked by record number and MV, MA and MN, 24 passing and
six retained tables agreed exactly with the respective conventions. One
passing report showed 82.89 and 3.01 where reconstruction gave 82.88 and
3.02 at 0.578 and 0.486 µm. Its passing value at 0.486 also differed by
0.01 percentage point. The rounding rule is empirical. Preserve original
exports when exact printed values matter.

All matched reports used 72 entries. For the 16 shorter arrays, all 160
stored percentile diameters fell in the predicted bins allowing 0.2% edge
tolerance, but none had volume past index 25. Verify a paired 70-entry
report for each lower limit, preferably with fine particles. Check the
last populated channels, ties and non-volume displays before extending scope.

## Interpreting measurement settings

Source: archived Microtrac FLEX Version 12 Software Operations Manual SW0007
(18 August 2023), pp. 208–214 and Appendix A pp. 381–384. The manual describes
export codes. The reader applies them to corresponding database fields and keeps
raw S3 values available. An unknown code remains null or raw.

| Stored field | Interpretation | Limits |
|---|---|---|
| app_type_id | 0 wet, 1 dry | Search returns the application and only exposes a carrier for wet runs. |
| particle_shape, particle_transparency | 0 irregular, 1 spherical. Transparency 0 absorbing, 1 transparent, 2 reflecting, 3 custom | Custom observed in two matched reports. Preserve the stored index when the report shows N/A. |
| filter_option, SizeRange | None/standard/broad and low/high/broad respectively, codes 0–2 | Gain is separate. Family 14 denotes S3000 analysis. |
| distribution_id | 0 volume, 1 number, 2 area, 3 intensity | The standard volume array remains volume regardless of stored perspective. |
| progression_id | 0 standard, 1 eighth root, 2 fourth root, 3 square root, 4 Tyler, 5 US | Projection limited to standard passing volume. |
| wet_setup | Flow as percent of full flow, power in W, ultrasonic duration and pre-run circulation in seconds, rinse and sequence counts, drain, deaeration, set-zero and dilution flags | Stored setup does not establish actual use. UltraOption remains a code. |
| dry_setup | Legacy feeder codes 0 none, 1 vibratory, 2 linear on the legacy bench. Keep Sync percentages separate from pressure. | Do not infer active hardware, pressure or feeder travel units from stored defaults. |

Across 76 candidate report pages, 68 matched on run ID and three stored means
(53 distinct database rows). All 68 showed AIR, TurboSync, 2R and Default(2).
Their carrier table still stored WATER. The reader separates these observed
cohort labels from individual settings. A dry search for WATER no longer matches
that inactive field. Shape and transparency agreed on all 68. Ten report
perspectives differed from the stored distribution. Check the report itself
before describing its display. Retain raw BenchConfig, UltraOption, resolution,
sensitivity and feeder settings when their individual meanings are ambiguous.

## How much of the legacy grid is verified?

Run with NODE_PATH configured as above, using ExampleDB and the archived ExportData folder.

```sh
node tools/audit_legacy.cjs "$MDB_DIR/ExampleDB.MDB" "$EXPORT_DIR"
```

The 16 rows contain eight distinct volume arrays. Only zero-based positions
14–25 carry volume. The two dry rows share one distribution. The 14 wet rows
represent seven. Standard progression uses four bins per doubling. SW0007
pp. 208–209 supports the wet and dry spans. The separate Reports/HTabularWide.txt
example contains 64 successive upper labels from 1408 to 0.02550 µm after two
larger entries. It is supporting evidence for the grid only.

All 160 percentile sizes fell inside the predicted bins with 0.2% boundary
tolerance. Shifting by one position in either direction or reversing the array
gave zero hits. For volume fractions w and geometric bin centers d, define
M(k) = sum(w × d^k). MV ≈ M(1), MA ≈ 1/M(-1), MN ≈ M(-2)/M(-3).
The largest relative error against stored means was 0.518% or less.
These comparisons test internal consistency. They reuse data from the same
measurements and do not independently validate FLEX rounding or empty bins.

The reader returns provisional_70 only for the two observed application spans,
a zero tail, a valid total, agreement on every percentile and mean errors at most
1%. This threshold is a reader check. Plots use nominal upper edges and preserve
the provisional label. In 382 archived en-US DAT files with 637 lines, inclusive
array bounds were 0–71 and display bounds 0–49 throughout. None was a paired
70-entry export. The remaining check needs a saved legacy record exported in
FLEX, ideally with fine particles. No new acquisition is required.
