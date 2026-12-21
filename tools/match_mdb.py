"""Find all exact channel matches for FLEX CSVs in a folder of local MDB copies."""
import argparse
import json
from pathlib import Path
import subprocess

from psa_translator import exports


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("csv", nargs="+", type=Path)
    args = parser.parse_args()
    targets = []
    for path in args.csv:
        data = path.read_bytes()
        channels = (exports.parse(data)["channels"] if exports.NAME.fullmatch(path.name)
                    else exports.parse_channel_table(data))
        targets.append({"csv": path.name, "channels": channels, "candidates": []})
    files = sorted(p for p in args.folder.iterdir() if p.suffix.lower() == ".mdb")
    if not files:
        parser.error("No MDB copies found")
    skipped = provisional = 0
    for path in files:
        payload = json.loads(subprocess.check_output(
            ["node", Path(__file__).with_name("mdb_result.cjs"), path, "all"]))
        for row in payload["results"]:
            channels = row["display"].get("channels")
            if row["display"].get("status") == "provisional_70":
                provisional += 1
                continue
            if not channels:
                skipped += 1
                continue
            for target in targets:
                if target["channels"] == channels:
                    target["candidates"].append({
                        "database": path.name, "sha256": payload["sha256"],
                        "run_data_id": row["run_data_id"], "status": row["display"]["status"]})
    for target in targets:
        del target["channels"]
    print(json.dumps({"unprojected_rows": skipped, "provisional_rows": provisional, "comparisons": targets}, indent=2))


if __name__ == "__main__":
    main()
