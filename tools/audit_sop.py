"""Read and compare psat SOP Options survey captures offline. Output may contain sample IDs."""
import argparse
import hashlib
import json
from pathlib import Path

# Dialog-relative coordinates from the reviewed English dry layout, never click targets.
PAGES = {
    "0": ("Identifiers", "title:72,174 id1:73,282 id2:72,343 notes:368,169"),
    "1": ("Timing", "setzero:234,107 run:234,206 runs:234,234 multi:69,262 scans:234,261"),
    "2-0": ("Analysis/Particle Information",
            "preset:91,163 new_name:91,215 refractive_index:494,162 transparency:447,221 shape:449,257"),
    "2-1": ("Analysis/Analysis Options", "mode:336,136 filter:340,310"),
    "2-2": ("Analysis/Advanced Analysis",
            "efficiency:206,179 function:205,214 spherical_gain:422,179 other_gain:422,251 minimum_drop:370,354"),
    "2-3": ("Analysis/Sample Loading", "high:275,157 low:275,186 enable:274,222"),
    "3": ("Perspective", "progression:82,114 distribution:82,185 upper:193,266 lower:193,299 residuals:102,363"),
    "4": ("TurboSync", "dispersion_psi:451,136 suction_psi:451,164 dispersion_kpa:497,133 suction_kpa:497,162"),
    "5": ("Auxiliary", "calc1:49,111 calc2:49,144 calc3:49,178 tolerance:359,111 calc_count:34,213 tolerance_count:359,144"),
}
GRID_IMAGE = "1fb5b33f4eae5353ac26a0bb096ec21393da8d9e6cb0d22e7eb435210ba0f42d"


def field(rows, spec):
    key, position = spec.split(":")
    x, y = map(int, position.split(","))
    matches = [r for r in rows if (r["x"], r["y"]) == (x, y)
               and r["kind"] in {"EDIT", "RICHEDIT50W", "STATIC", "COMBOBOX", "BUTTON", "LISTBOX"}]
    if len(matches) != 1:
        raise ValueError(f"Missing or ambiguous {key}")
    row = matches[0]
    value = row["text"]
    if row["kind"] == "BUTTON":
        if value not in ("Enable", "Dry Multi-Scan:") or row["check"] not in (0, 1):
            raise ValueError(f"Unexpected checkbox {key}")
        value = bool(row["check"])
    if row["kind"] == "LISTBOX":
        value = row["count"]
        if value != 0:
            raise ValueError("Populated auxiliary lists require separate inspection")
    if row["kind"] == "COMBOBOX":
        if not 0 <= row["index"] < len(row["choices"]) or row["choices"][row["index"]] != value:
            raise ValueError(f"Invalid selection for {key}")
    return key, {"value": value, "enabled": row["enabled"], **({"choices": row["choices"]} if "choices" in row else {})}


def page_fields(page, rows, specs):
    # W07: absorbing coffee has no index editor. Never substitute the stored index.
    if page == "Analysis/Particle Information" and not any(
            r["kind"] == "EDIT" and (r["x"], r["y"]) == (494, 162) for r in rows):
        if (field(rows, "transparency:447,221")[1]["value"] != "Absorbing"
                or any(r["text"] == "Refractive Index:" for r in rows)
                or sum(r["kind"] == "EDIT" for r in rows) != 1):
            raise ValueError("Unrecognized particle layout")
        fields = dict(field(rows, s) for s in specs.split() if not s.startswith("refractive_index:"))
        fields["refractive_index"] = {"value": None, "visible": False}
        return fields
    return dict(field(rows, spec) for spec in specs.split())


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def survey(path):
    if read(path) != [v[0] for v in PAGES.values()]:
        raise ValueError("Unexpected SOP layout")
    settings, controls, images = {}, {}, {}
    for suffix, (page, specs) in PAGES.items():
        prefix = f"{path}.{suffix}"
        data = read(prefix)
        rows = data["controls"]
        tabs = sorted((r for r in rows if r["kind"] == "SysTabControl32"), key=lambda r: r["y"])
        if (data["title"] != "SOP Options" or data["action"] != "Survey"
                or [r["index"] for r in tabs] != list(map(int, suffix.split("-")))
                or [r["pages"][r["index"]] for r in tabs] != page.split("/")):
            raise ValueError(f"Unverified page {page}")
        settings[page] = page_fields(page, rows, specs)
        controls[page] = [{k: v for k, v in r.items() if k not in ("handle", "parent")} for r in rows]
        images[page] = hashlib.sha256(Path(prefix + ".png").read_bytes()).hexdigest()
    # Exact identification of a visually reviewed grid, not a general grid reader.
    if images["Perspective"] != GRID_IMAGE:
        raise ValueError("Perspective image changed. Review both grids independently.")
    settings["Perspective"]["grid_reference"] = {"source": "reviewed O06 PNG",
        "percentiles": [10, 20, 30, 40, 50, 60, 70, 80, 90, 95], "size_percent": [None] * 10}
    return settings, controls, images


def compare(before, after):
    first, a, ia = survey(before)
    second, b, ib = survey(after)
    return {"control_count": sum(map(len, a.values())),
            "settings_changes": [k for k in first if first[k] != second[k]],
            "control_changes": [k for k in a if a[k] != b[k]],
            "images_for_review": [k for k in ia if ia[k] != ib[k]]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after", nargs="?")
    args = parser.parse_args()
    report = compare(args.before, args.after) if args.after else survey(args.before)[0]
    print(json.dumps(report, indent=2))
