"""Checks on redacted evidence. Never invoke the live desktop from pytest."""
import csv
import json
from pathlib import Path
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
CATALOG = json.loads((DOCS / "commands.json").read_text(encoding="utf-8"))["desktop"]
EVIDENCE = json.loads((DOCS / CATALOG["evidence"]).read_text(encoding="utf-8"))


def rows(key):
    with (DOCS / CATALOG[key]).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def test_desktop_inventory_is_scoped_and_has_evidence():
    assert CATALOG["commissioning_only"]
    controls = rows("inventory")
    assert len({(r["screen"], r["group"], r["label"]) for r in controls}) == len(controls)
    plan = (ROOT / "TESTING.md").read_text(encoding="utf-8")
    for row in controls:
        assert row["evidence"] and f'| {row["case"]} |' in plan
        if row["exposure"] != "visible":
            assert row["desktop_test"] == "inventory"
    assert {r["label"] for r in controls if r["desktop_test"] == "switched"} == {
        "Enable Remote Control", "Disable Remote Control"}
    assert set(EVIDENCE["panel_inventory"].values()) == set(EVIDENCE["verified_navigation"].values())
    assert set(EVIDENCE["postcondition_mismatch"]).isdisjoint(EVIDENCE["verified_navigation"])


def test_fields_include_controls_without_a_dedicated_handler():
    fields = rows("fields")
    for group in fields:
        assert len(set(group["fields"].split())) == int(group["count"])
    buttons = next(r for r in fields if r["owner"] == "frmMeasurementSOP"
                   and r["type"] == "System.Windows.Forms.Button")
    assert {"_ButtonClose", "_ButtonOptions"} <= set(buttons["fields"].split())


def test_event_index_separates_topic_links_and_dialog_actions():
    events = rows("candidates")
    keys = {(r["owner"], r["candidate"], r["event"]) for r in events}
    assert len(keys) == len(events)
    assert ("FlexMain", "C1TopicBarMeasSOP", "LinkClick") in keys
    assert ("FlexMain", "C1TopicBarTools", "LinkClick") in keys
    assert ("frmMeasurementSOP", "ButtonClose", "Click") in keys


def test_remote_sequence_and_restoration():
    active = True
    for step in EVIDENCE["remote"]:
        assert step["sent"] == (active != step["requested"])
        active = step["requested"]
        assert step["after"] == ("Disable Remote Control" if active else "Enable Remote Control")
        assert step["active_labels"] == int(active)
    assert active and EVIDENCE["link"]["restored"]["reply"] == "K"
    assert EVIDENCE["refused"]["D21"] == "modal dialog"
    assert set(EVIDENCE["sop"]["opened"]) <= set(EVIDENCE["sop"]["readback"])


@pytest.mark.skipif(not shutil.which("powershell.exe"), reason="Windows PowerShell guard replay")
def test_windows_remote_guard_without_desktop():
    subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-File",
                    str(ROOT / "tests" / "desktop_guard.ps1")], check=True, timeout=30)
