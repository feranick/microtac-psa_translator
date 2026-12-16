"""Decode the commissioned Sync display layout and compare it to an independent export."""
from __future__ import annotations

import argparse
import json
import math
from datetime import datetime
from itertools import batched, pairwise
from pathlib import Path
from types import SimpleNamespace

from .exports import _distribution, parse

# Counts include empty slots. Assumptions are specific to the observed display configuration.
COUNTS = {"701": 1, "702": 1, "703": 1, "704": 1, "705": 20, "706": 20, "707": 18, "708": 150}


def frame(item: dict) -> list[float]:
    label = item["command"]
    if label not in COUNTS or item.get("tx_hex") != f"37 0{label[-1]}":
        raise ValueError(f"Unknown or misencoded selector {label}")
    lines = item.get("payload", "").split("\r\n")
    if lines[0] or lines[-1] or len(lines) != COUNTS[label] + 2:
        raise ValueError(f"Unexpected framing or field count for {label}")
    values = [float(s) for s in lines[1:-1]]
    if not all(map(math.isfinite, values)):
        raise ValueError(f"Non-finite value from {label}")
    if label in ("702", "703", "704") and values[0] <= 0:
        raise ValueError(f"Invalid mean diameter from {label}")
    if label == "705":
        pct, sizes = values[::2], values[1::2]
        if (not 0 <= pct[0] <= pct[-1] <= 100 or any(a >= b for a, b in pairwise(pct))
                or sizes[0] <= 0 or any(a > b for a, b in pairwise(sizes))):
            raise ValueError("Unexpected FLEX percentiles")
    if label == "707":
        padded = False
        for size, volume, width in batched(values, 3, strict=True):
            if size == volume == width == 0:
                padded = True
            elif padded or size <= 0 or not 0 <= volume <= 100 or width < 0:
                raise ValueError("Unexpected FLEX peak")
    return values


def decode(captures: list[dict]) -> dict:
    """Require one complete capture per selector. An interrupted probe is not a result."""
    fields = {}
    for item in captures:
        label = item["command"]
        if item.get("reply") != "K":
            raise ValueError(f"{label} was not acknowledged")
        if label == "1" and item.get("tx_hex") == "31":
            continue
        if label in fields:
            raise ValueError(f"Repeated selector {label}")
        fields[label] = frame(item)
    if missing := COUNTS.keys() - fields.keys():
        raise ValueError(f"Missing selectors {sorted(missing)}")

    def rows(label, keys):
        values = fields[label]
        return [dict(zip(keys, values[i:i+len(keys)], strict=True)) for i in range(0, len(values), len(keys))]

    pct = fields["705"]
    peaks = rows("707", ("diameter_um", "volume_pct", "width"))
    while peaks and not any(peaks[-1].values()):
        peaks.pop()
    return {"loading_factor": fields["701"][0],
            "summary": {key: fields[label][0] for key, label in
                        (("MV(um)", "702"), ("MA(um)", "703"), ("MN(um)", "704"))},
            "percentiles_um": {f"D{p:g}": size for p, size in zip(pct[::2], pct[1::2])},
            "size_percent_slots": rows("706", ("size_um", "percentile")),
            "peaks": peaks, "channels": _distribution(batched(fields["708"], 3, strict=True))}


def read(*, channels: bool, stopped) -> dict:
    from . import config, profile
    from .instrument import Stopped

    simulated = config.simulated()
    start = datetime.now().astimezone()
    if simulated:
        records = json.loads((Path(__file__).parent / "sim/sync_display.json").read_bytes())
    else:
        from . import flex_link
        endpoint = profile.load()["display"]
        if not (endpoint["port"] and endpoint["serial"]):
            raise ValueError("No verified display endpoint configured")
        args = SimpleNamespace(action="tables", psat=endpoint["port"], serial=endpoint["serial"],
                               selectors=tuple(COUNTS))
        report = flex_link.check(args, stopped=stopped, validate=frame)
        if stopped():
            raise Stopped("Cancelled during display read")
        if not report["ok"]:
            last = report["captures"][-1] if report["captures"] else {}
            raise ValueError(f"Display read {last.get('command', '')} stopped. {report['detail']}")
        records = report["captures"]
    result = decode(records)
    count = len(result["channels"])
    if not channels:
        del result["channels"]
    return {"simulated": simulated, "source": "simulator replay" if simulated else "FLEX display",
            "started_at": start.isoformat(), "ended_at": datetime.now().astimezone().isoformat(),
            "channel_count": count, "record": None,
            "note": "Sequential display reads have no record ID. Zero-filled Size Percent slots may be blank.",
            **result}


def compare(captures: list[dict], csv_data: bytes) -> dict:
    display = decode(captures)
    export = parse(csv_data)
    matched = {k: display[k] == export[k] for k in ("percentiles_um", "peaks", "channels")}
    matched.update({k: export["summary"].get(k) == v for k, v in display["summary"].items()})
    return {"csv_record": export["record"], "matches": matched, "all_compared_values_match": all(matched.values()),
            "loading_factor": display["loading_factor"], "channel_count": len(display["channels"]),
            "unchecked": ["loading_factor", "size_percent_slots"],
            "warning": "The display supplies no record ID. Numeric agreement alone cannot identify a run."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("captures", type=Path, nargs="+")
    args = parser.parse_args()
    records = []
    for source in args.captures:
        document = json.loads(source.read_text(encoding="utf-8-sig"))
        if isinstance(document, dict):
            if document.get("ok") is not True:
                raise ValueError(f"Incomplete probe in {source.name}")
            document = document["captures"]
        records.extend(document)
    result = compare(records, args.export.read_bytes())
    print(json.dumps(result, indent=2))
    return 0 if result["all_compared_values_match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
