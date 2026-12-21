# Calculating Area and Number distributions offline

For an identified `dat_result` or `database_result`, add `"perspective":"area"`
or `"perspective":"number"`. Use `"perspective":"volume"` for a comparable
volume table. Keep the same source identity and SHA-256 across requests.
Set `"channels":true` to return every row. Retrieve `plot_file` with `get_file`.
Omitting perspective preserves the original workflow. No FLEX recalculation
or instrument access occurs.

The calculated basis appears in `projection.basis` and the plot heading.
`channels` contains upper size_um, channel_pct, passing_pct at the upper edge,
lower_edge_um and retained_pct at the lower edge.
`projection.estimated_peaks`, `projection.estimated_percentiles_um` and `projection.estimated_sd_um` describe
the calculated curve. Top-level percentiles, summary, graphic statistics and
peaks remain as archived. Never relabel a stored peak summary as a calculated
one. See [peak separation](#peak-separation) for the inferred method and error ranges.

## Conversion

Use the full-precision stored standard volume percentages, before display rounding.
For zero-based bin i, coarse first, the nominal geometric center in µm is
`d = 1408 × 2^(-(i + 0.5)/4)`. Round d to one decimal from 100 µm up, two
from 1 to 100 and three below 1. This empirical convention reproduced the
available tables. The smallest bins lack direct evidence.

For each bin calculate `w = V / d^k` with k = 0 for volume, 1 for area and
3 for number. Normalize to `100 × w / sum(w)`. The powers follow from particle
volume scaling with diameter cubed and area with diameter squared. This is
a size-model conversion. No particles were counted individually.

Round the normalized percentages to hundredths and apply any remainder to
the largest channel. Refuse an ambiguous correction on a tie. Percent passing
equals 100 minus the sum of preceding channels. Percent retained sums through
the current channel. Display labels use the archived standard edges.

Percentiles use the unrounded weights. Invert a local cubic through four
cumulative points in log diameter, falling back to log-linear interpolation
if the cubic reverses inside the bin. Estimate SD as (D84 − D16)/2.
This is an approximation. FLEX SW0007 pp. 35–36 describes the reported
quantities and mode widths. The interpolation and center rounding were
inferred empirically.

## Evidence and limits, December 18

The 382 DAT exports include 23 Number files (22 distinct native arrays),
5 Area and 354 Volume. The DAT stores the standard volume vector even
when the displayed basis changes. Direct channel checks used the separate
PDF tables. Match on original record, acquisition minute, MV, MA and MN.
Require one unique standard volume array for each matched report.

| Basis | PDF pages | Distinct tables | Upper passing / lower retained pages | Exact size, channel and cumulative rows |
|---|---:|---:|---:|---:|
| Number | 9 | 5 | 1 / 8 | 450 / 450 |
| Area | 5 | 5 | 1 / 4 | 250 / 250 |

The 10 distinct tables cover six acquisitions. These are the same examples
used to infer center rounding. Across the distinct tables, ideal unrounded
centers missed 33 printed channel values. Rounded centers matched all 500.

| Basis | Stored percentile comparisons | Median absolute relative error | Maximum | Maximum SD error |
|---|---:|---:|---:|---:|
| Number | 230 | 0.048% | 0.410% | 0.173% |
| Area | 50 | 0.022% | 0.100% | 0.040% |

One acquisition had identical set-zero and run signals and identical native
volume in both DATs. Its stored Area and Number D50s were 32.22 and 23.18 µm.
The estimates were 32.219 and 23.175 µm.

Only standard 72-entry data with zero volume beyond the 50-bin display are
supported. The legacy 70-entry grid remains provisional and is excluded.
An occupied index above 34 for Number or 30 for Area triggers a warning.
Across all DATs three Area and one Volume requests had ambiguous corrections.
Number calculations succeeded for all 382 files. A successful calculation
alone does not verify the values against a FLEX report.

## Recheck

Run from the checkout with the project environment and pypdf available.
The PDF folders must use the archived report layout. Only aggregate statistics
are printed. The test exits unsuccessfully on unresolved or mismatched tables.

```sh
.venv/bin/python tools/audit_perspectives.py "$FLEX/ExportData" "$FLEX/Databases" "$FLEX/ExportData" "$FLEX/Reports"
```

Prioritize independently acquired saved tables with fine particles, tied maxima
and multiple modes for further checks.

## Peak separation

The archived FLEX 12 SW0007 manual, pp. 35–36, describes the diameter as
each mode's median and the width as its 16th-to-84th percentile span. The
boundary rule and numerical interpolation below are empirical. Neither
the saved peak count nor the saved percentages enter the prediction.

1. Scan rounded, total-corrected channel percentages from coarse to fine.
   Track the highest value until a fall greater than 0.20 percentage points.
   Then track the lowest value until a rise greater than 0.20 points. The
   confirming bin starts the next mode. Repeat from this bin. A shallow
   shoulder may stay in one mode. The split may occur after the local minimum.
2. Keep a split only when at least 1% of the whole distribution lies on
   each side. This models the observed small tails. Three excluded trailing
   shares were 0.38%, 0.71% and 0.98%. The exact vendor threshold is unknown.
   The comparison uses binary floating point on hundredth-rounded channels.
   Changes exactly at 0.20 can depend on numeric representation.
3. Let H and L be percent passing at the coarse and fine boundaries.
   The share is H − L. Report tenths of a percent, assigning any rounding
   remainder to the largest mode. Use the selected basis for the percentage,
   even where the archive field is named volume_pct.
4. For local quantile q, evaluate the original cumulative curve at
   L + q × (H − L). Diameter is D50. Width is D84 − D16, in µm.
   Multi-mode medians use the four-point log-bin interpolation above.
   Width endpoints use six neighboring cumulative values with a monotonicity
   check and four-point fallback. This reduced median absolute relative width
   error from 0.357% to 0.207%. A single mode uses the whole curve quantiles.

Each estimated peak has share_pct, diameter_um, width_um, first_index and
last_index. Indices are inclusive, zero-based and coarse to fine, including
zero-valued end bins. Use archived peaks when reporting what FLEX recorded.
Use estimates to compare calculated perspectives. Apply only to the supported
50-bin grid. More than five modes have no validation here.

### R12 offline check, December 18

Run from the project environment with the archive reader dependencies.

```sh
.venv/bin/python tools/audit_peaks.py "$EXPORT_DIR" --mdb "$MDB_DIR"
```

| Number of modes | 1 | 2 | 3 | 4 | 5 |
|---|---:|---:|---:|---:|---:|
| DAT files | 187 | 169 | 23 | 2 | 1 |

All 382 counts matched, including 195 multi-mode files with 420 peaks.
There were 376 distinct native-array and basis pairs. All shares matched
in 192 multi-mode files. Three files differed by 0.1 percentage point on
a rounding boundary. Count agreement alone does not establish the exact
vendor split position in empty bins.

| Multi-mode error | Median absolute relative | Maximum absolute relative | Within 1% |
|---|---:|---:|---:|
| Diameter | 0.075% | 2.812% | 417/420 |
| Width | 0.207% | 3.746% | 392/420 |

One file had tied maximum channels requiring a correction. The production
reader still refuses the ambiguous display table. The audit checks both
choices and uses the larger error per field. Both choices reproduced the
count and shares. The audit reports share errors in percentage points.

The 390 standard 72-entry MDB rows overlap the DAT archive. All counts
matched. In the subset of 29 rows with no matching run trace after rounding
detector values to ten decimals, all counts and all 15 multi-mode share
breakdowns matched. All 30 diameters and widths were within 1%. These checks
are retrospective and include repeated acquisitions.
