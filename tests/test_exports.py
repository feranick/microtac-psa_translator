"""Replay the measured 50-channel format without hardware or a user's data directory."""
import json
from pathlib import Path

import pytest

from psa_translator import api, exports, mcp_server, profile
from psa_translator.facility import FAC

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "MTData_16_12_2026_12_41_15.csv"
DATA = (ROOT / "psa_translator" / "sim" / SOURCE).read_bytes().replace(b"\r\n", b"\n")
LATEST = {"sample": {"kind": "last_result"}}


def test_inventory_has_a_plan_for_each_known_command():
    catalog = json.loads((ROOT / "docs/commands.json").read_text(encoding="utf-8"))
    plan = (ROOT / "TESTING.md").read_text(encoding="utf-8")
    selectors = set("01345689:R") | {"2" + c for c in ";<=>?@A"} | {f"70{i}" for i in range(1, 10)}
    assert len(catalog["commands"]) == len(selectors)
    assert {r.get("label", r["bytes"]) for r in catalog["commands"]} == selectors
    wire = catalog["wire"]
    assert not wire["agent_raw_serial_access"]
    assert (ROOT / "docs" / wire["display_capture"]).is_file()
    flow = wire["display_workflow"]
    assert flow["kind"] == "display_result" and not flow["record_id_available"]
    assert flow["sequence"] == ["1"] + [f"70{i}" for i in range(1, 9)]
    assert f'| {flow["test"]} |' in plan
    for row in catalog["commands"]:
        if row["bytes"] == "7":
            assert bytes.fromhex(row["tx_hex"]) == bytes([55, int(row["label"][-1])])
        case = catalog["cases"][row["test"]]
        if row.get("label", row["bytes"]) in flow["sequence"]:
            assert case["workflow"] == flow["kind"]
        assert f'| {row["test"]} |' in plan
        assert case["requires"] and case["check"] and case["workflow"]
        assert (case["authorization"] == "read_only") == (case["kind"] == "read")
        if row["status"] in ("observed", "verified"):
            assert row["observed"]["seconds"] > 0 and row["observed"]["reply"]
    for row in catalog["other_sources"]:
        assert f'| {row["test"]} |' in plan


@pytest.mark.parametrize("ending", [b"\r", b"\n", b"\r\n"])
def test_coffee(ending):
    r = exports.parse(DATA.replace(b"\n", ending))
    assert r["record"] == 27 and r["acquired_local"] == "2026-12-16T12:41"
    assert r["title"] == "Example ground coffee" and "sop" not in r
    assert r["summary"]["MV(um)"] == 412.7
    assert [r["percentiles_um"][f"D{i}"] for i in (10, 50, 90)] == [99.21, 372.9, 812.1]
    assert [p["diameter_um"] for p in r["peaks"]] == [793.8, 378.8, 109.4]
    assert len(r["channels"]) == 50 and r["channels"][-1]["size_um"] == 0.289


@pytest.mark.parametrize("bad", [DATA[:-20], DATA.replace(b"372.9", b"nan"), DATA.replace(b"10,99.21", b"50,99.21"),
                                 DATA.replace(b"98.66", b"97.66"), DATA.replace(b"412.7", b"inf"),
                                 DATA.replace(b"Peaks,,", b"Summary Data,,")])
def test_corrupt_exports_are_refused(bad):
    with pytest.raises(ValueError):
        exports.parse(bad)


def test_newest_by_export_time_and_no_silent_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(exports.time, "sleep", lambda _: None)
    with pytest.raises(ValueError, match="No MTData"):
        exports.read_result(tmp_path)
    (tmp_path / SOURCE).write_bytes(DATA)
    (tmp_path / "MTData_30_11_2026_15_00_00.csv").write_bytes(DATA)
    assert exports.read_result(tmp_path)["source"] == SOURCE
    newer = tmp_path / "MTData_01_01_2027_12_00_00.csv"
    newer.write_bytes(DATA[:-20])
    with pytest.raises(ValueError):
        exports.read_result(tmp_path)
    assert exports.read_result(tmp_path, SOURCE)["record"] == 27
    monkeypatch.setattr(exports.time, "sleep", lambda _: newer.write_bytes(DATA))
    with pytest.raises(ValueError, match="changed"):
        exports.read_result(tmp_path)
    (tmp_path / "MTData_1_1_2027_12_00_00.csv").write_bytes(DATA)
    with pytest.raises(ValueError, match="Ambiguous"):
        exports.read_result(tmp_path)


def test_stray_mtdata_files_ignored_when_older_and_refused_when_newer(tmp_path, monkeypatch):
    import os
    monkeypatch.setattr(exports.time, "sleep", lambda _: None)
    only_stray = tmp_path / "MTData_notes.csv"
    only_stray.write_bytes(b"notes")
    with pytest.raises(ValueError, match="MTData_notes.csv"):
        exports.read_result(tmp_path)

    valid = tmp_path / SOURCE
    valid.write_bytes(DATA)
    base_ns = valid.stat().st_mtime_ns
    os.utime(only_stray, ns=(base_ns - 10_000_000_000, base_ns - 10_000_000_000))
    bad_date_old = tmp_path / "MTData_31_02_2026_12_00_00.csv"
    bad_date_old.write_bytes(DATA)
    os.utime(bad_date_old, ns=(base_ns - 5_000_000_000, base_ns - 5_000_000_000))
    assert exports.read_result(tmp_path)["source"] == SOURCE

    newer_stray = tmp_path / "MTData_2027-01-01.csv"
    newer_stray.write_bytes(DATA)
    os.utime(newer_stray, ns=(base_ns + 5_000_000_000, base_ns + 5_000_000_000))
    with pytest.raises(ValueError, match="MTData_2027-01-01.csv"):
        exports.read_result(tmp_path)
    assert exports.read_result(tmp_path, SOURCE)["record"] == 27
    newer_stray.unlink()

    bad_date_new = tmp_path / "MTData_31_02_2027_12_00_00.csv"
    bad_date_new.write_bytes(DATA)
    os.utime(bad_date_new, ns=(base_ns + 5_000_000_000, base_ns + 5_000_000_000))
    with pytest.raises(ValueError, match="MTData_31_02_2027_12_00_00.csv"):
        exports.read_result(tmp_path)


@pytest.mark.parametrize("study", [{"kind": "result"}, {"kind": "result", "source": "../" + SOURCE},
                                   {"kind": "result", "source": None}, {"kind": "last_result", "channels": "yes"},
                                   {"kind": "last_result", "source": SOURCE}, {"kind": "measure"},
                                   {"kind": "select_sop"}, {"kind": "raw", "command": "4"}])
def test_unsupported_requests_rejected_before_start(study):
    assert not api.run_studies({"x": study})["started"]


def test_chat_summary_then_complete_distribution(monkeypatch, tmp_path):
    monkeypatch.setenv("PSAT_EXPORT_DIR", str(tmp_path))  # simulator must use fixture
    summary = mcp_server.run_studies(LATEST)["results"]["sample"]
    assert summary["simulated"] and summary["source"] == SOURCE and "channels" not in summary
    detail = {"kind": "result", "source": summary["source"], "channels": True}
    out = mcp_server.run_studies({"detail": detail})
    r = out["results"]["detail"]
    assert r["sha256"] == summary["sha256"] and len(r["channels"]) == 50
    assert "compacted" not in out


def test_export_only_backend(tmp_path, monkeypatch):
    monkeypatch.setenv("PSAT_MODE", "instrument")
    monkeypatch.setenv("PSAT_EXPORT_DIR", str(tmp_path))
    (tmp_path / SOURCE).write_bytes(DATA)
    fmt = api.study_format()
    assert set(fmt["format"]["kinds"]) == {"diagnostics", "last_result", "result", "list_sops",
                                           "current_sop", "display_result", "database_search", "database_result", "dat_search", "dat_result"}
    assert not fmt["go_ahead_kinds"] and api.instrument()["instrument"]["reachable"] is None
    assert not api.validate_request({"m": {"kind": "move", "to_mm": 1}})["ok"]
    assert api.run_studies(LATEST, inline=True)["state"] == "refused"
    profile.set_value("reviewed", True)
    out = api.run_studies(LATEST, inline=True)
    assert out["state"] == "finished" and out["results"]["sample"]["simulated"] is False


def test_shared_directory_is_admin_only(monkeypatch):
    from lab_translator.facility import current_user
    FAC.init()
    FAC.clear_cache()
    policy, _ = FAC.load_policy()
    restricted = ["database_search", "database_result", "dat_search", "dat_result", "last_result", "result", "current_sop", "display_result"]
    policy["users"][current_user()] = {"allowed": True, "kinds": restricted}
    FAC.save_policy(policy, "test")
    monkeypatch.setenv("PSAT_ACCESS", "user")
    FAC.clear_cache()
    assert not set(restricted).intersection(api.study_format()["format"]["kinds"])
    for kind in ("current_sop", "display_result", "database_search", "dat_search"):
        assert not api.run_studies({"probe": {"kind": kind}})["started"]
    assert not api.run_studies(LATEST)["started"]
