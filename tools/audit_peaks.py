"""Compare empirical peak predictions to stored DAT or MDB values. Aggregate only."""
from collections import Counter
from pathlib import Path
from statistics import median
import argparse
import hashlib
import json

from psa_translator import dat, database, perspective as model


def predict(row, basis):
    try:
        return model.calculate(row["std_volume_pct"], basis)[0]["estimated_peaks"], False
    except ValueError as exc:
        if "tied" not in str(exc):
            raise
    # A tied maximum leaves the exact table ambiguous. Test every possible correction.
    units = [round(x*100) for x in model.weights(row["std_volume_pct"], basis)]
    possible = []
    for i, x in enumerate(units):
        if x == max(units):
            corrected = units.copy()
            corrected[i] += 10000 - sum(units)
            possible.append(model.estimate_peaks(corrected))
    return possible, True


def audit(rows):
    counts = Counter()
    histogram = Counter()
    errors = {"diameter_um": [], "width_um": [], "share_pct": []}
    distinct = set()
    for row in rows:
        basis = (row.get("distribution") or row["settings"]["stored_distribution"]).lower()
        distinct.add((basis, tuple(row["std_volume_pct"])))
        actual = row["peaks"]
        histogram[len(actual)] += 1
        counts["files"] += 1
        counts["multi"] += len(actual) > 1
        predicted, tied = predict(row, basis)
        counts["tied"] += tied
        variants = predicted if tied else [predicted]
        if any(len(v) != len(actual) for v in variants):
            counts["count_mismatch"] += 1
            continue
        counts["count_match"] += 1
        if len(actual) == 1:
            continue
        counts["peaks"] += len(actual)
        exact = True
        for i, peak in enumerate(actual):
            for k, stored in (("diameter_um","diameter_um"), ("width_um","width"), ("share_pct","volume_pct")):
                delta = max(abs(v[i][k]-peak[stored]) for v in variants)
                errors[k].append(delta if k == "share_pct" else 100*delta/peak[stored])
                if k == "share_pct" and delta > 1e-8:
                    exact = False
        counts["all_multi_shares_match"] += exact
    counts["distinct_volume_basis_pairs"] = len(distinct)
    return {"counts": dict(counts), "histogram":dict(histogram),
            "multi_peak_errors":{k: {"median":median(v), "max":max(v), "within_1":sum(e<=1 for e in v)}
                                 for k,v in errors.items() if v}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", type=Path)
    parser.add_argument("--mdb", type=Path)
    args = parser.parse_args()
    rows = [dat.parse(p.read_bytes()) for p in args.exports.iterdir() if p.suffix.lower()==".dat"]
    if not rows:
        parser.error("No DAT files")
    results = {"dat":audit(rows)}
    if args.mdb:
        records = []
        for p in args.mdb.iterdir():
            if p.suffix.lower() == ".mdb":
                data = p.read_bytes()
                _, items = database.read_mdb(data, hashlib.sha256(data).hexdigest(), "all")
                records.extend(r for r in items if r["array_length"] == 72)
        results["mdb72"] = audit(records)
        traces = {tuple(round(x,10) for x in r["detectors"]["run_flux"]) for r in rows}
        results["mdb72_without_dat_trace"] = audit(
            r for r in records if tuple(round(x,10) for x in r["detectors"]["run_flux"]) not in traces)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
