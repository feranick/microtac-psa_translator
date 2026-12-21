"""Offline FLEX archive studies. Only the configured root is ever enumerated."""
from __future__ import annotations

from datetime import date
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

from . import config

KINDS = ("database_search", "database_result", "dat_search", "dat_result")
FILTERS = ("title", "sample_id_1", "sample_id_2", "saved_sop", "particle", "carrier", "application")
MAX_BYTES = 128 * 1024 * 1024


def valid_name(value):
    return (isinstance(value, str) and 4 < len(value) <= 255 and value.lower().endswith(".mdb")
            and not re.search(r'[/:\\\x00-\x1f]', value))


def check(study):
    is_dat = study["kind"] in ("dat_search", "dat_result")
    keys = {"kind"} if is_dat else {"kind", "database"}
    errors = []
    if "database" in study and not valid_name(study["database"]):
        errors.append("database must be an exact MDB basename")
    if study["kind"] in ("database_search", "dat_search"):
        keys.update(("application", "match", "from_date", "to_date", "offset", "limit"))
        if is_dat:
            keys.remove("application")
        if "application" in study and study["application"] not in ("wet", "dry"):
            errors.append("application must be wet or dry")
        if not isinstance(study.get("match", ""), str) or len(study.get("match", "")) > 128:
            errors.append("match must be text of at most 128 characters")
        for key, low, high in (("offset", 0, 10**9), ("limit", 1, 25)):
            value = study.get(key, low)
            if type(value) is not int or not low <= value <= high:
                errors.append(f"{key} must be an integer from {low} to {high}")
        for key in ("from_date", "to_date"):
            if key in study:
                try:
                    if date.fromisoformat(study[key]).isoformat() != study[key]:
                        raise ValueError
                except (TypeError, ValueError):
                    errors.append(f"{key} must be YYYY-MM-DD")
        if not errors and study.get("from_date", "") > study.get("to_date", "9999-12-31"):
            errors.append("from_date must not exceed to_date")
    else:
        from .perspective import EXPONENT
        keys.add("perspective")
        if "perspective" in study and (not isinstance(study["perspective"], str) or study["perspective"] not in EXPONENT):
            errors.append("perspective must be volume, number or area")
        keys.update(("run_data_id", "sha256", "channels", "detectors"))
        if type(study.get("detectors", False)) is not bool:
            errors.append("detectors must be boolean")
        if is_dat:
            keys.remove("run_data_id")
            keys.add("source")
            value = study.get("source")
            if not isinstance(value, str) or not re.fullmatch(r"[^/:\\\x00-\x1f]{1,251}\.[dD][aA][tT]", value):
                errors.append("source must be an exact DAT basename from dat_search")
        else:
            if "database" not in study:
                errors.append("database required from database_search")
            if type(study.get("run_data_id")) is not int or not 1 <= study["run_data_id"] <= 2147483647:
                errors.append("run_data_id must be a positive 32-bit integer")
        if not isinstance(study.get("sha256"), str) or not re.fullmatch("[0-9a-f]{64}", study["sha256"]):
            errors.append("sha256 required from the corresponding search")
        if not isinstance(study.get("channels", False), bool):
            errors.append("channels must be boolean")
    if set(study) - keys:
        errors.append("unknown database study keys")
    return errors


def root():
    if config.simulated():
        return Path(__file__).parent / "sim"
    value = os.environ.get("PSAT_DATABASE_DIR", "").strip()
    return Path(value).expanduser() if value else None


def sources():
    if config.simulated():
        return {"Example.MDB": root() / "database.json"}
    folder = root()
    if not folder or not folder.is_absolute() or not folder.is_dir():
        raise ValueError("Configure PSAT_DATABASE_DIR with an absolute archive directory")
    return {p.name: p for p in sorted(folder.iterdir()) if valid_name(p.name)
            and not p.is_symlink() and p.is_file()}


def read(path, study):
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Archive exceeds 128 MiB")
    digest = hashlib.sha256(data).hexdigest()
    if study.get("sha256", digest) != digest:
        raise ValueError("Database changed. Repeat database_search")
    key = study.get("run_data_id")
    if config.simulated():
        rows = json.loads(data)
        return digest, [r for r in rows if key is None or r["run_data_id"] == key]
    return read_mdb(data, digest, key)


def read_mdb(data, digest, key):
    node = shutil.which("node")
    if not node:
        raise RuntimeError("Install Node 24 and mdb-reader per docs/mdb.md")
    env = os.environ.copy()
    local = Path(sys.prefix) / "mdb" / "node_modules"
    if local.is_dir():
        env.setdefault("NODE_PATH", str(local))
    child = subprocess.run([node, Path(__file__).with_name("mdb_reader.cjs"), "-", str(key or "list")],
                           input=data, capture_output=True, timeout=30, env=env)
    if child.returncode:
        if b"Cannot find module 'mdb-reader'" in child.stderr:
            raise RuntimeError("Configure mdb-reader per docs/mdb.md")
        raise ValueError("MDB read failed or run unavailable")
    result = json.loads(child.stdout)
    if result["sha256"] != digest:
        raise ValueError("Database snapshot mismatch")
    return digest, result["results"]


def execute(study, stopped):
    errors = check(study)
    if errors:
        raise ValueError(", ".join(errors))
    if study["kind"] in ("dat_search", "dat_result"):
        from . import dat
        return dat.execute(study, stopped)
    files = sources()
    if not files:
        raise ValueError("No MDB copies found in PSAT_DATABASE_DIR")
    if "database" in study:
        if study["database"] not in files:
            raise ValueError("Database unavailable. Repeat database_search")
        files = {study["database"]: files[study["database"]]}
    detail = study["kind"] == "database_result"
    query = study.get("match", "").casefold().strip()
    matches, skipped = [], []
    for name, path in files.items():
        if stopped():
            from .instrument import Stopped
            raise Stopped()
        try:
            digest, rows = read(path, study)
        except (OSError, ValueError, subprocess.TimeoutExpired):
            if detail:
                raise
            skipped.append(name)
            continue
        identity = {"database": name, "sha256": digest}
        if detail:
            if len(rows) != 1 or rows[0]["run_data_id"] != study["run_data_id"]:
                raise ValueError("Run unavailable")
            row = rows[0]
            display = row.pop("display")
            row["projection"] = {k: v for k, v in display.items() if k != "channels"}
            if "channels" in display:
                row["channels"] = display["channels"]
            if "perspective" in study:
                from .perspective import apply
                apply(row, study["perspective"])
            if not study.get("detectors"):
                row.pop("detectors", None)
            if not study.get("channels"):
                row.pop("std_volume_pct", None)
            return {**identity, **row, "source": name, "simulated": config.simulated()}
        for row in rows:
            if "application" in study and row.get("application") != study["application"]:
                continue
            when = (row.get("acquired_local") or "")[:10]
            if ("from_date" in study or "to_date" in study) and not (
                    when and study.get("from_date", "") <= when <= study.get("to_date", "9999-12-31")):
                continue
            if query and not any(query in str(text or "").casefold()
                                 for text in (name, *(row.get(k) for k in FILTERS))):
                continue
            matches.append({**identity, **{k: row.get(k) for k in (
                "run_data_id", "acquired_local", *FILTERS, "summary_um", "is_average")}})
    if skipped and len(skipped) == len(files):
        raise ValueError("No archives readable. Check MDB format, size and reader installation")
    matches.sort(key=lambda r: (r["database"], r["run_data_id"]))
    matches.sort(key=lambda r: r["acquired_local"] or "", reverse=True)
    start = study.get("offset", 0)
    end = start + study.get("limit", 10)
    return {"simulated": config.simulated(), "matches": matches[start:end], "total": len(matches),
            "next_offset": end if end < len(matches) else None, "databases_read": len(files)-len(skipped),
            "skipped_databases": skipped, "search_complete": not skipped}
