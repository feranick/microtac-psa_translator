"""Historical reads of the commissioned Sync 50-channel FLEX export layout."""
from __future__ import annotations

import csv
import hashlib
import io
import math
import re
import time
from datetime import datetime
from pathlib import Path

NAME = re.compile(r"MTData_[0-9]{1,2}_[0-9]{1,2}_[0-9]{4}(?:_[0-9]{1,2}){3}\.csv", re.I)
MAX_BYTES = 1_000_000


def timestamp(name: str) -> datetime:
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("Use a FLEX filename like MTData_16_12_2026_12_41_15.csv without folders")
    return datetime.strptime(name, "MTData_%d_%m_%Y_%H_%M_%S.csv")


def _number(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Non-finite value in FLEX table")
    return value


def _distribution(rows) -> list[dict]:
    distribution = []
    for row in rows:
        d, fraction, passing = map(_number, row)
        if d <= 0 or not 0 <= fraction <= passing <= 100:
            raise ValueError("Invalid FLEX channel")
        if distribution:
            prior = distribution[-1]
            if d >= prior["size_um"] or abs(prior["passing_pct"] - prior["channel_pct"] - passing) > 0.05:
                raise ValueError("Inconsistent FLEX channels")
        distribution.append({"size_um": d, "channel_pct": fraction, "passing_pct": passing})
    if (len(distribution) != 50 or distribution[0]["passing_pct"] != 100
            or abs(sum(c["channel_pct"] for c in distribution) - 100) > 0.5):
        raise ValueError("Incomplete or unsupported distribution (expected 50 channels totaling 100%)")
    return distribution


def parse_channel_table(data: bytes) -> list[dict]:
    """FLEX's four-column-block Tabular Data CSV. No identifiers or acquisition time."""
    rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
    if next(rows, []) != ["Size(um)", "%Chan", "%Pass"] * 4:
        raise ValueError("Expected a four-block FLEX distribution")
    blocks = [[] for _ in range(4)]
    for row in rows:
        if not any(row):
            continue
        if len(row) != 12:
            raise ValueError("Expected 12 columns in FLEX distribution")
        for i, block in enumerate(blocks):
            triple = row[3*i:3*i+3]
            if any(triple):
                block.append(triple)
    return _distribution(triple for block in blocks for triple in block)


def parse(data: bytes) -> dict:
    """Support CR-only files and FLEX's padded whitespace. Preserve original summary labels."""
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = data.decode("cp1252")
    rows = []
    for row in csv.reader(io.StringIO(text, newline=""), strict=True):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) != 3:
            raise ValueError("Expected three columns in FLEX CSV")
        rows.append(tuple(" ".join(cell.split()) for cell in row))

    def section(header):
        if rows.count(header) != 1:
            raise ValueError(f"Missing or repeated FLEX heading {header}")
        return rows.index(header)

    summary_start = section(("Summary Data", "", ""))
    summary_end = section(("User Defined Calculations", "", ""))
    pct = section(("", "%Tile", "Size(um)"))
    sizes = section(("Size Percent", "", ""))
    peaks = section(("Dia(um)", "Volume %", "Width"))
    channels = section(("Size(um)", "%Chan", "% Pass"))
    if not summary_start < summary_end < pct < sizes < peaks < channels:
        raise ValueError("Unexpected FLEX table order")
    meta = {k.rstrip(":"): v for k, v, _ in rows[:summary_start]}
    required = {"Title", "ID 1", "ID 2", "Db Rec#", "Date", "Time"}
    if len(meta) != summary_start or not required <= meta.keys():
        raise ValueError("Missing or repeated FLEX identifiers")
    acquired = datetime.strptime(f"{meta['Date']} {meta['Time']}", "%m/%d/%Y %I:%M %p")
    summary = {key.rstrip(":"): _number(value) for _, key, value in rows[summary_start + 1:summary_end]}
    if len(summary) != summary_end - summary_start - 1 or not {"MV(um)", "MN(um)", "MA(um)"} <= summary.keys():
        raise ValueError("Missing or repeated summary values")
    percentiles = {}
    previous, last = -1, 0
    for _, label, size in rows[pct + 1:sizes]:
        p, diameter = _number(label), _number(size)
        if not 0 <= p <= 100 or p <= previous or diameter <= 0 or diameter < last:
            raise ValueError("Invalid percentile ordering")
        percentiles[f"D{p:g}"] = diameter
        previous, last = p, diameter
    if not {"D10", "D50", "D90"} <= percentiles.keys():
        raise ValueError("Expected D10, D50 and D90")
    modes = []
    for row in rows[peaks + 1:channels]:
        d, vol, width = map(_number, row)
        if d <= 0 or not 0 <= vol <= 100 or width < 0:
            raise ValueError("Invalid FLEX peak")
        modes.append({"diameter_um": d, "volume_pct": vol, "width": width})
    distribution = _distribution(rows[channels + 1:])
    return {"record": int(meta["Db Rec#"]), "acquired_local": acquired.isoformat(timespec="minutes"),
            "title": meta["Title"], "sample_id_1": meta["ID 1"], "sample_id_2": meta["ID 2"],
            "summary": summary, "percentiles_um": percentiles, "peaks": modes,
            "channel_count": len(distribution), "channels": distribution}


def _select(folder: Path, name: str | None) -> Path:
    if name is not None:
        timestamp(name)
        return folder / name
    files = [p for p in folder.iterdir() if p.name.lower().startswith("mtdata_") and p.suffix.lower() == ".csv"]
    if not files:
        raise ValueError("No MTData CSV in the configured FLEX export directory")
    dated, stray = [], []
    for p in files:
        try:
            dated.append((timestamp(p.name), p))
        except ValueError:
            stray.append(p)
    if not dated:
        names = ", ".join(sorted(p.name for p in stray))
        raise ValueError(f"Unrecognized MTData CSV name(s) with no valid FLEX export: {names}")
    newest = max(t for t, _ in dated)
    matches = [p for t, p in dated if t == newest]
    if len(matches) != 1:
        raise ValueError("Ambiguous latest export. Select an exact filename")
    winner = matches[0]
    if stray:
        winner_mtime = winner.stat().st_mtime_ns
        newer = []
        for p in stray:
            try:
                st = p.stat()
            except OSError:
                newer.append(p.name)
            else:
                if st.st_mtime_ns >= winner_mtime:
                    newer.append(p.name)
        if newer:
            raise ValueError(
                f"Unrecognized MTData CSV is at least as new as {winner.name}: {', '.join(sorted(newer))}. "
                "Verify whether FLEX changed its export format or move the stray file out of the export folder"
            )
    return winner


def read_result(folder: Path, name: str | None = None, *, channels: bool = False) -> dict:
    path = _select(folder, name)
    if path.is_symlink() or not path.is_file() or path.resolve().parent != folder.resolve():
        raise ValueError(f"Expected a regular export in the configured directory ({path.name})")
    before = path.stat()
    if not 0 < before.st_size <= MAX_BYTES:
        raise ValueError("Empty or oversized FLEX export")
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    time.sleep(0.25)
    after = path.stat()
    if ((before.st_ino, before.st_size, before.st_mtime_ns) != (after.st_ino, after.st_size, after.st_mtime_ns)
            or len(data) != after.st_size or _select(folder, name) != path):
        raise ValueError("FLEX export changed during reading. Wait for export to finish")
    result = parse(data)
    if not channels:
        del result["channels"]
    return {"source": path.name, "sha256": hashlib.sha256(data).hexdigest(), **result}
