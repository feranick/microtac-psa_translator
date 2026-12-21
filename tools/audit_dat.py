"""Compare FLEX DATs against one or more local MDB snapshot folders without writing to either."""
import argparse
import hashlib
from collections import Counter, defaultdict
import json
import math
from pathlib import Path

from psa_translator import dat, database


def agrees(x, y):
    if isinstance(x, list):
        return isinstance(y, list) and len(x) == len(y) and all(map(agrees, x, y))
    if isinstance(x, dict):
        return isinstance(y, dict) and all(agrees(v, y.get(k)) for k, v in x.items())
    if isinstance(x, (float, int)) and isinstance(y, (float, int)):
        return math.isclose(x, y, abs_tol=1e-12, rel_tol=1e-12)
    return x == y


def compare(d, r):
    diag = {**r["diagnostics"], "setzero_local": (r["diagnostics"]["setzero_local"] or "")[:19]}
    return {
        "original_record": d["original_record"] == r["run_data_id"],
        "labels": all(d[k] == r[k] for k in ("title", "sample_id_1", "sample_id_2")),
        "sop": d["saved_sop"] == r["saved_sop"] and d["user_modified"] == r["user_modified"],
        "particle": d["particle"] == r["particle"],
        "settings": agrees(d["settings"], r["settings"]),
        "diagnostics": agrees(d["diagnostics"], diag),
        "volume": agrees(d["std_volume_pct"], r["std_volume_pct"]),
        "means": all(agrees(d["summary_um"][k], r["summary_um"][k]) for k in ("MA", "MV", "MN")),
        "sd": agrees(d["summary_um"]["SD"], r["summary_um"]["SD"]),
        "distribution": d["distribution"] == r["settings"]["stored_distribution"],
        "percentiles": agrees(d["percentiles"], r["percentiles"]),
        "peaks": agrees(d["peaks"], r["peaks"]),
    }


def audit(paths, records, details=False):
    by_time = defaultdict(list)
    for r in records:
        by_time[(r["acquired_local"] or "")[:19]].append(r)
    counts, distributions, passed = Counter(), Counter(), Counter()
    traces, matched_traces, unmatched = set(), set(), []
    for path in paths:
        d = dat.parse(path.read_bytes())
        trace = tuple(d["detectors"]["run_flux"])
        traces.add(trace)
        counts["files"] += 1
        distributions[d["distribution"]] += 1
        candidates = [r for r in by_time[d["acquired_local"]] if agrees(d["detectors"], r.get("detectors"))]
        if not candidates:
            counts["unmatched"] += 1
            if details:
                unmatched.append({"source": path.name, "sha256": d["sha256"]})
            continue
        counts["matched"] += 1
        matched_traces.add(trace)
        checks = [compare(d, r) for r in candidates]
        for k in checks[0]:
            passed[k] += any(c[k] for c in checks)
        counts["at_least_one_candidate_passes_all_checks"] += any(all(c.values()) for c in checks)
        counts["no_matching_perspective"] += not any(c["distribution"] for c in checks)
        counts["same_perspective_and_calculations"] += any(
            all(c[k] for k in ("distribution", "peaks", "percentiles", "sd")) for c in checks)
        ids = {(r["database"], r["run_data_id"]) for r in candidates if d["original_record"] == r["run_data_id"]}
        counts["unique_basename_and_id"] += len(ids) == 1
        counts["multiple_basenames_for_id"] += len(ids) > 1
    return {"counts": dict(counts), "distributions": dict(distributions), "distinct_run_flux": len(traces),
            "matched_distinct_run_flux": len(matched_traces), "files_with_agreement": dict(passed),
            **({"unmatched_files": unmatched} if details else {})}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", type=Path)
    parser.add_argument("folders", type=Path, nargs="+")
    parser.add_argument("--details", action="store_true", help="Include unmatched filenames and digests locally")
    parser.add_argument("--recover", type=Path, help="Write unmatched records to a NEW private JSON file")
    args = parser.parse_args()
    records = []
    for folder in args.folders:
        for path in sorted(folder.iterdir()):
            if path.suffix.lower() == ".mdb" and path.is_file() and not path.is_symlink():
                data = path.read_bytes()
                _, rows = database.read_mdb(data, hashlib.sha256(data).hexdigest(), "all")
                records.extend(dict(row, database=path.name) for row in rows)
    paths = sorted(p for p in args.exports.iterdir() if p.suffix.lower() == ".dat"
                   and p.is_file() and not p.is_symlink())
    if not records or not paths:
        parser.error("Expected MDB records and DAT exports")
    report = audit(paths, records, args.details or args.recover)
    if args.recover:
        recovered = []
        for item in report["unmatched_files"]:
            row = dat.parse((args.exports / item["source"]).read_bytes())
            if row["sha256"] != item["sha256"]:
                parser.error("DAT changed during recovery")
            recovered.append({**item, **row})
        with args.recover.open("x", encoding="utf-8") as output:
            args.recover.chmod(0o600)
            json.dump(recovered, output, indent=2, ensure_ascii=False)
        if not args.details:
            report.pop("unmatched_files")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
