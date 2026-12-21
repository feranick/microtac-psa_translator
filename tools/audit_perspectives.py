"""Check calculated distributions against local FLEX DAT and PDF archives."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
from statistics import median

from psa_translator import dat, perspective


def pdf_table(text):
    header = "Size(um) %Chan"
    table = text.split(header)[-1].splitlines()
    if header not in text or table[0].strip() not in ("%Retn", "%Pass"):
        raise ValueError("Missing channel table")
    values = []
    for line in table[1:]:
        if not re.fullmatch(r"[.0-9 ]+", line):
            break
        nums = list(map(float, line.split()))
        if len(nums) not in (3, 6):
            raise ValueError("Unexpected PDF table columns")
        values.extend(tuple(nums[i:i+3]) for i in range(0, len(nums), 3))
    if len(values) != 50:
        raise ValueError("Incomplete PDF table")
    return table[0].strip() == "%Retn", sorted(values, reverse=True)


def pdf_key(text):
    def field(label):
        return re.search(re.escape(label) + r"\s*([^\n]+)", text)[1].strip()
    stamp = datetime.strptime(field("Acquired Date") + " " + field("Acquired Time"),
                              "%m/%d/%Y %I:%M %p").isoformat(timespec="minutes")
    return (int(field("Database Record")), stamp, *(float(field(k+"(um):")) for k in ("MV", "MA", "MN")))


def pdf_pages(folders):
    from pypdf import PdfReader
    for folder in folders:
        for path in folder.rglob("*"):
            if path.suffix.lower() == ".pdf" and path.is_file() and path.stat().st_size:
                for page in PdfReader(path).pages:
                    text = page.extract_text()
                    if re.search("Distribution (Area|Number)", text):
                        yield text


def audit(records, pages):
    lookup = defaultdict(set)
    errors = defaultdict(list)
    counters = defaultdict(Counter)
    distinct = defaultdict(set)
    for row in records:
        key = (row["original_record"], row["acquired_local"][:16],
               *(row["summary_um"][k] for k in ("MV", "MA", "MN")))
        volume = tuple(row["std_volume_pct"])
        lookup[key].add(volume)
        basis = row["distribution"].lower()
        if basis == "volume":
            continue
        info, _ = perspective.calculate(volume, basis)
        stats = counters[basis]
        stats["dat_files"] += 1
        distinct[basis, "dat"].add(volume)
        for item in row["percentiles"]:
            pct = f"D{item['pct']:g}"
            estimate = info["estimated_percentiles_um"][pct]
            errors[basis, "percentiles"].append(100*abs(estimate/item["size_um"]-1))
        errors[basis, "sd"].append(100*abs(info["estimated_sd_um"]/row["summary_um"]["SD"]-1))
    for text in pages:
        basis = re.search("Distribution (Area|Number)", text)[1].lower()
        stats = counters[basis]
        stats["pdf_pages"] += 1
        candidates = lookup[pdf_key(text)]
        if len(candidates) != 1:
            stats["unresolved_pages"] += 1
            continue
        volume, = candidates
        retained, reported = pdf_table(text)
        distinct[basis, "pdf"].add(tuple(reported))
        _, rows = perspective.calculate(volume, basis)
        stats["retained_pages" if retained else "passing_pages"] += 1
        for r, (size, channel, cumulative) in zip(rows, reported, strict=True):
            stats["rows"] += 1
            stats["size_matches"] += size == r["lower_edge_um" if retained else "size_um"]
            stats["channel_matches"] += channel == r["channel_pct"]
            stats["cumulative_matches"] += cumulative == r["retained_pct" if retained else "passing_pct"]
    result = {}
    for basis, stats in counters.items():
        summary = dict(stats)
        for source in ("dat", "pdf"):
            summary["distinct_"+source] = len(distinct[basis, source])
        for metric in ("percentiles", "sd"):
            e = errors[basis, metric]
            if e:
                summary[metric] = {"count":len(e), "median_abs_relative_pct":median(e),
                                   "max_abs_relative_pct":max(e)}
        result[basis] = summary
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exports", type=Path)
    parser.add_argument("pdf_folders", nargs="+", type=Path)
    args = parser.parse_args()
    files = [p for p in args.exports.iterdir() if p.suffix.lower() == ".dat" and p.is_file()]
    result = audit((dat.parse(p.read_bytes()) for p in files), pdf_pages(args.pdf_folders))
    print(json.dumps(result, indent=2))
    if set(result) != {"area", "number"} or any(
            not r.get("rows") or r.get("unresolved_pages")
            or any(r[k] != r["rows"] for k in ("size_matches","channel_matches","cumulative_matches"))
            for r in result.values()):
        raise SystemExit("Incomplete or mismatched perspective audit")
