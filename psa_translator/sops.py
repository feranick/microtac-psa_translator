"""Read the visible FLEX chooser or a saved list. Selection indices never identify the current SOP."""
from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime
from pathlib import Path


def _names(combo: dict) -> list[str]:
    items = combo["items"]
    if not items or combo["count"] != len(items):
        raise ValueError("Missing or incomplete SOP list")
    names = []
    for i, item in enumerate(items):
        if item["index"] != i or not isinstance(item["text"], str):
            raise ValueError("Invalid SOP row")
        names.append(item["text"].strip())
    return names


def saved_names(combos: list) -> list[str]:
    try:
        lists = [_names(combo) for combo in combos]
    except (KeyError, TypeError, AttributeError) as ex:
        raise ValueError("Expected the two FLEX SOP chooser lists") from ex
    if len(lists) != 2:
        raise ValueError("Expected exactly two SOP lists")
    saved, alternate = sorted(lists, key=len)
    if (not all(saved) or len(set(n.casefold() for n in saved)) != len(saved)
            or "LAST USED" in saved
            or sorted(alternate) != sorted(saved + ["", "LAST USED"])):
        raise ValueError("SOP lists are ambiguous or inconsistent. Refresh the capture")
    return saved


def current(data: dict) -> dict:
    names = saved_names(data["lists"])
    base, modified = data["base_sop"], data["user_modified"]
    stamp = datetime.fromisoformat(data["observed_at"])
    if stamp.utcoffset() is None or base not in names or type(modified) is not bool:
        raise ValueError("Cannot verify the displayed base SOP and modification flag")
    return {"base_sop": base, "user_modified": modified, "observed_at": stamp.isoformat(),
            "source": "FLEX Measurement SOP window", "sops": names, "total": len(names),
            "note": ("User Modified is YES. The active settings may differ from the saved SOP."
                     if modified else "FLEX shows User Modified NO.")}


def desktop_read() -> dict:
    """Run only in the FLEX desktop. Never open, click or dismiss a dialog."""
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    script = Path(__file__).with_name("read_sops.ps1")
    proc = subprocess.run([str(shell), "-NoProfile", "-NonInteractive", "-File", str(script), "-IncludeCurrent"],
                          capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    if proc.returncode:
        reason = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        raise RuntimeError("Live SOP unknown. Check the open Measurement SOP window in FLEX. "
                           + (reason[0][:240] if reason else "Desktop read failed"))
    return current(json.loads(proc.stdout))


def list_sops(path: Path, match: str = "") -> dict:
    before = path.stat()
    if before.st_size > 1_000_000:
        raise ValueError("SOP snapshot too large")
    data = path.read_bytes()
    after = path.stat()
    if before.st_mtime_ns != after.st_mtime_ns or len(data) != before.st_size:
        raise ValueError("SOP snapshot changed while reading")
    try:
        saved = saved_names(json.loads(data))
    except (UnicodeError, json.JSONDecodeError) as ex:
        raise ValueError("Expected the two FLEX SOP chooser lists") from ex
    found = [n for n in saved if match.strip().casefold() in n.casefold()]
    return {"source": path.name, "file_modified": datetime.fromtimestamp(after.st_mtime).astimezone().isoformat(),
            "snapshot_only": True, "active_sop_known": False, "total": len(saved), "matched": len(found),
            "sops": found, "note": "Saved names only. File time may differ from capture time. Current SOP unknown."}
