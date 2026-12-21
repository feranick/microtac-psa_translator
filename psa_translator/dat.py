"""FLEX 12.2.0 en-US dry Sync DAT exports. SW0007 Appendix A, pp. 381–386.

Only the observed 637-line variant. Offsets below are zero-based. No security
identifiers, original file paths or unparsed imaging payloads in the result.
"""
from datetime import datetime
import hashlib
import math
import re


def parse(data: bytes) -> dict:
    if len(data) > 1_000_000:
        raise ValueError("Oversize DAT")
    lines = data.decode("utf-8-sig").splitlines()
    anchors = {0: "en-US", 24: "14", 25: "-1", 27: "1", 31: "S3000",
               82: "0", 84: "1408", 85: "0.243", 114: "0", 115: "86",
               203: "0", 204: "86", 347: "0", 348: "71", 431: "0", 432: "49",
               568: "0", 611: "True", 625: "12.2.0"}
    if len(lines) != 637 or any(lines[i] != value for i, value in anchors.items()):
        raise ValueError("Unsupported DAT layout")

    def stamp(i):
        # Avoid dependence on the machine's AM/PM locale.
        m = re.fullmatch(r"(\d+)/(\d+)/(\d{4}) (\d+):(\d\d):(\d\d) (AM|PM)", lines[i])
        if not m or not 1 <= int(m[4]) <= 12:
            raise ValueError("Invalid local DAT date")
        month, day, year, hour, minute, second = map(int, m.groups()[:6])
        return datetime(year, month, day, hour % 12 + 12 * (m[7] == "PM"), minute, second).isoformat()

    def number(i):
        x = float(lines[i])
        if not math.isfinite(x):
            raise ValueError("Non-finite DAT value")
        return x

    def vector(start, size):
        return [number(i) for i in range(start, start + size)]

    edges = vector(433, 50)
    volume = vector(349, 72)
    if (edges[0] != 1408 or edges[-1] != 0.289 or any(a <= b for a, b in zip(edges, edges[1:]))
            or min(volume) < 0 or abs(sum(volume)-100) > 0.001 or any(volume[50:])):
        raise ValueError("Invalid standard volume or edge table")
    count = int(lines[421])
    distribution = int(lines[81])
    if count not in range(1, 7) or distribution not in (0, 1, 2):
        raise ValueError("Invalid peak count or distribution")
    peaks = [{"diameter_um": number(303+i), "volume_pct": number(297+i), "width": number(309+i)}
             for i in range(count)]
    if any(p["diameter_um"] <= 0 or not 0 <= p["volume_pct"] <= 100 or p["width"] < 0 for p in peaks):
        raise ValueError("Invalid DAT peak")
    levels = vector(61, 10)
    if any(not 0 < x < 100 for x in levels) or any(a >= b for a, b in zip(levels, levels[1:])):
        raise ValueError("Unsupported percentile settings")
    return {
        "sha256": hashlib.sha256(data).hexdigest(), "original_record": int(lines[1]) or None,
        "acquired_local": stamp(15), "recalculated_local": stamp(22),
        "title": lines[39], "sample_id_1": lines[40], "sample_id_2": lines[41],
        "saved_sop": lines[567], "user_modified": int(lines[565]), "particle": lines[59],
        "application": "dry", "distribution": ("Volume", "Number", "Area")[distribution],
        "summary_um": {"MV": number(425), "MA": number(423), "MN": number(424), "SD": number(426)},
        "graphic_statistics": {"Mz": number(509), "Kg": number(510), "gSD": number(511), "Ski": number(512)},
        "percentiles": [{"pct": x, "size_um": number(315+i)} for i, x in enumerate(levels)],
        "peaks": peaks, "standard_edges_um": edges, "std_volume_pct": volume,
        "detectors": {"setzero_flux": vector(116, 87), "run_flux": vector(205, 87)},
        "diagnostics": {"setzero_local": stamp(429), "transmission": number(292),
                        "loading_factor": number(293), "rms_residual_fraction": number(486),
                        "cs": number(422), "bench_status": int(lines[427]),
                        "laser_power_levels": vector(294, 3), "measurement_cbm": number(523),
                        "setzero_cbm": number(524), "setzero_laser1_level": number(622)},
        "settings": {"software_version": lines[625], "run_time_s": number(94), "setzero_time_s": number(95),
                     "number_of_runs": int(lines[93]), "analysis_mode_id": int(lines[47]),
                     "filter_option": int(lines[50]), "analysis_gain": int(lines[51]),
                     "shape_code": int(lines[56]), "transparency_code": int(lines[57]),
                     "stored_particle_refindex": number(54), "stored_carrier": lines[90]},
    }


def example():
    """Synthetic parser fixture only. Never import into FLEX."""
    fields = ["0"] * 637
    for i, value in {
        0:"en-US", 1:7, 15:"1/2/2025 1:02:03 PM", 22:"1/2/2025 1:02:03 PM",
        24:14, 25:-1, 27:1, 31:"S3000", 39:"Simulated dry sample", 40:"Example", 41:"A",
        47:14, 50:1, 51:2, 54:1.5, 59:"coffee", 84:1408, 85:0.243, 90:"WATER",
        93:1, 94:40, 95:10, 115:86, 204:86, 292:0.99, 293:0.15, 297:100, 303:320,
        309:25, 348:71, 357:100, 421:1, 423:320, 424:320, 425:320,
        429:"1/2/2025 1:01:00 PM", 432:49, 486:0.012, 567:"Example", 611:"True", 625:"12.2.0"
    }.items():
        fields[i] = str(value)
    for i in range(10):
        fields[61+i] = str(5+10*i)
        fields[315+i] = "320"
    from .perspective import EDGES
    for i, edge in enumerate(EDGES[:-1]):
        fields[433+i] = str(edge)
    return "\r\n".join(fields).encode()


def execute(study, stopped):
    from . import config
    from .instrument import Stopped

    if config.simulated():
        files = {"Example.DAT": None}
    else:
        folder = config.export_dir()
        files = {p.name: p for p in sorted(folder.iterdir())
                 if p.suffix.lower() == ".dat" and not p.is_symlink() and p.is_file()}
    if not files:
        raise ValueError("No archived DAT files in PSAT_EXPORT_DIR")
    detail = study["kind"] == "dat_result"
    if detail:
        source = study["source"]
        if source not in files:
            raise ValueError("DAT unavailable. Repeat dat_search")
        files = {source: files[source]}
    matches, skipped = [], []
    query = study.get("match", "").casefold().strip()
    for name, path in files.items():
        if stopped():
            raise Stopped()
        try:
            if path is None:
                data = example()
            else:
                with path.open("rb") as stream:
                    data = stream.read(1_000_001)
            row = parse(data)
        except (ValueError, OSError, OverflowError):
            if detail:
                raise
            skipped.append(name)
            continue
        if detail:
            if row["sha256"] != study["sha256"]:
                raise ValueError("DAT changed. Repeat dat_search")
            if "perspective" in study:
                from .perspective import apply
                apply(row, study["perspective"])
            if not study.get("detectors"):
                del row["detectors"]
            if not study.get("channels"):
                del row["std_volume_pct"], row["standard_edges_um"]
            return {"simulated": config.simulated(), "source": name, **row}
        if not study.get("from_date", "") <= row["acquired_local"][:10] <= study.get("to_date", "9999-12-31"):
            continue
        if query and not any(query in x.casefold() for x in (
                name, row["title"], row["sample_id_1"], row["sample_id_2"], row["saved_sop"], row["particle"])):
            continue
        matches.append({"source": name, **{k: row[k] for k in (
            "sha256", "original_record", "acquired_local", "title", "sample_id_1", "sample_id_2",
            "saved_sop", "distribution", "summary_um")}})
    matches.sort(key=lambda r: r["acquired_local"], reverse=True)
    start = study.get("offset", 0)
    end = start + study.get("limit", 10)
    return {"simulated": config.simulated(), "matches": matches[start:end], "total": len(matches),
            "next_offset": end if end < len(matches) else None, "search_complete": not skipped,
            "skipped_count": len(skipped), "skipped_examples": skipped[:10]}
