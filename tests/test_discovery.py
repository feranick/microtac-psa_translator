"""Commissioning captures stay separate from live hardware control."""
import json
from pathlib import Path

import pytest

from psa_translator import api, bridge, config, display, exports, instrument, profile, sops


def captures():
    return json.loads((Path(display.__file__).parent / "sim/sync_display.json").read_text(encoding="utf-8"))


def test_readback_matches_coffee():
    evidence_path = Path(__file__).parent / "data/commissioning-2026-12-16.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    pilot = evidence["coffee_pilot"]
    assert pilot["events"][-1]["reply"] == "S" and not pilot["serial_completion_confirmed"]
    assert json.loads((evidence_path.parent / evidence["corrected_capture"]).read_bytes()) == captures()
    decoded = display.decode(captures())
    assert decoded["loading_factor"] == pilot["html_report"]["loading_factor"] == 0.1815
    assert decoded["size_percent_slots"] == [{"size_um": 0, "percentile": 0}] * 10
    assert len(decoded["peaks"]) == 3 and len(decoded["channels"]) == 50
    expected = pilot["subsequent_export"]
    csv = (config.export_dir() / expected["filename"]).read_bytes()
    assert exports.parse(csv)["record"] == expected["record"]
    assert expected["percentiles_um"].items() <= decoded["percentiles_um"].items()
    assert len(decoded["channels"]) == expected["channels"]
    assert display.compare(captures(), csv)["all_compared_values_match"]
    result = display.compare(captures(), csv.replace(b"412.7", b"412.8"))
    assert not result["all_compared_values_match"] and not result["matches"]["MV(um)"]


@pytest.mark.parametrize("invalid", [{"tx_hex": "37 30 31"}, {"payload": "\r\nnan\r\n"},
                                     {"payload": "\r\n0.1815"}, {"reply": "N"}, {"payload": "\r\n"}])
def test_bad_frames(invalid):
    rows = captures()
    rows[1].update(invalid)
    with pytest.raises(ValueError):
        display.decode(rows)


def test_incomplete_capture():
    with pytest.raises(ValueError, match="Missing"):
        display.decode(captures()[:-1])


def test_list_sops_workflow(tmp_path, monkeypatch):
    request = {"catalog": {"kind": "list_sops", "match": "Coffee"}}
    result = api.run_studies(request, inline=True)["results"]["catalog"]
    assert result["snapshot_only"] and not result["active_sop_known"]
    assert result["sops"] == ["COFFEE", "COFFEE_MYSTERY"]
    assert result["total"] == 3 and result["simulated"]
    fixture = config.sop_snapshot()
    monkeypatch.setenv("PSAT_MODE", "instrument")
    monkeypatch.setenv("PSAT_EXPORT_DIR", str(tmp_path / "no_csv"))
    monkeypatch.setenv("PSAT_SOP_SNAPSHOT", str(fixture))
    profile.set_value("reviewed", True)
    result = api.run_studies(request, inline=True)["results"]["catalog"]
    assert result["matched"] == 2 and not result["simulated"]
    for bad in ({"path": "any.json"}, {"match": []}, {"match": "x" * 129}):
        assert not api.validate_request({"bad": {"kind": "list_sops", **bad}})["ok"]


def test_stale_or_ambiguous_chooser_is_rejected(tmp_path):
    snapshot = tmp_path / "capture.json"
    pairs = json.loads(config.sop_snapshot().read_text(encoding="utf-8"))
    for malformed in ([], [{"count": 0, "items": []}], pairs[:1], [pairs[1], pairs[1]],
                      [dict(pairs[0], count=1), pairs[1]]):
        snapshot.write_text(json.dumps(malformed), encoding="utf-8")
        with pytest.raises(ValueError):
            sops.list_sops(snapshot)
    pairs[0]["items"][0]["text"] = "COFFEE"
    snapshot.write_text(json.dumps(pairs), encoding="utf-8")
    with pytest.raises(ValueError, match="ambiguous"):
        sops.list_sops(snapshot)


def test_current_sop_is_read_from_both_fields():
    lists = json.loads(config.sop_snapshot().read_text(encoding="utf-8"))
    data = {"base_sop": "CAFFE", "user_modified": True, "observed_at": "2026-12-16T13:11:19-05:00",
            "lists": lists}
    assert sops.current(data)["user_modified"] is True
    assert sops.current(dict(data, user_modified=False))["user_modified"] is False
    for bad in ({"base_sop": "LAST USED"}, {"user_modified": "NO"}, {"observed_at": "2026-12-16"}):
        with pytest.raises(ValueError):
            sops.current({**data, **bad})


def test_real_sop_never_uses_snapshot_or_simulator(monkeypatch):
    monkeypatch.setenv("PSAT_MODE", "instrument")
    reader = instrument.connect()
    monkeypatch.setattr(bridge.Link, "heartbeat", lambda self: {"alive": True, "mode": "sim"})
    with pytest.raises(RuntimeError, match="unknown"):
        reader.current_sop()
    monkeypatch.setattr(bridge.Link, "heartbeat", lambda self: {"alive": True, "mode": "instrument"})
    monkeypatch.setattr(bridge.Link, "call", lambda *a, **kw: {"simulated": True})
    with pytest.raises(RuntimeError, match="unknown"):
        reader.current_sop()


def test_live_read_kinds_and_simulator():
    for kind in ("current_sop", "display_result"):
        assert not api.validate_request({"x": {"kind": kind, "port": "COM3"}})["ok"]
    chooser = {"a": {"kind": "current_sop"}}
    measurement = {"b": {"kind": "display_result", "channels": True}}
    assert not api.validate_request({**chooser, **measurement})["ok"]
    a = api.run_studies(chooser, inline=True)["results"]["a"]
    b = api.run_studies(measurement, inline=True)["results"]["b"]
    assert a["simulated"] and a["user_modified"] and a["base_sop"] == "CAFFE"
    assert b["simulated"] and b["record"] is None and len(b["channels"]) == 50
    assert b["percentiles_um"]["D50"] == 372.9
    instrument.local()._write(chooser_open=False)
    with pytest.raises(RuntimeError, match="unknown"):
        instrument.local().current_sop()


def test_historical_channel_export():
    channels = display.decode(captures())["channels"]
    table = [["Size(um)", "%Chan", "%Pass"] * 4]
    for i in range(36):
        row = []
        for j in range(i, i + 144, 36):
            row.extend(map(str, channels[j].values()) if j < len(channels) else [""] * 3)
        table.append(row)
    data = "\r".join(",".join(row) for row in table).encode()
    assert exports.parse_channel_table(data) == channels
    with pytest.raises(ValueError):
        exports.parse_channel_table(data.rsplit(b"\r", 1)[0])
    with pytest.raises(ValueError):
        exports.parse(data)


def test_audit_tier1_and_read_sops_hygiene(monkeypatch):
    import importlib.util
    from psa_translator import winsetup

    ps1 = (Path(sops.__file__).with_name("read_sops.ps1")).read_text(encoding="utf-8")
    assert "$root.FindAll([System.Windows.Automation.TreeScope]::Children, $filter)" in ps1
    assert "$root.FindAll([System.Windows.Automation.TreeScope]::Descendants" not in ps1

    st = config.settings()
    assert st["PSAT_EXPORT_DIR"] == str(config.export_dir())
    assert st["PSAT_SOP_SNAPSHOT"] == str(config.sop_snapshot())

    assert "serial" in winsetup.MODULES

    monkeypatch.setenv("PSAT_MODE", "instrument")
    info = bridge.info()
    assert "TEMPLATE" not in (info.get("why") or "")

    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location("build_installer", root / "installer" / "build_installer.py")
    bi = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(bi)
    assert "TESTING.md" in bi.DOCS
    sample = ('<a href="tools/read_sops.ps1">ps</a> <a href="docs/commands.json">j</a> '
              '<a href="TESTING.html#setup">t</a> <a href="#local">a</a> '
              '<a href="https://example.org/file.json">ext</a>')
    rewritten = bi.doc_links_to_repo(sample, ver="2026.12.18.3")
    assert "/blob/2026.12.18.3/tools/read_sops.ps1" in rewritten
    assert "/blob/2026.12.18.3/docs/commands.json" in rewritten
    assert 'href="TESTING.html#setup"' in rewritten
    assert 'href="#local"' in rewritten
    assert 'href="https://example.org/file.json"' in rewritten


def test_facility_reach_handles_config_only_status(monkeypatch, tmp_path):
    from psa_translator import facility

    assert facility._reach()["ok"] is True

    monkeypatch.setenv("PSAT_MODE", "instrument")
    monkeypatch.setenv("PSAT_EXPORT_DIR", str(tmp_path))
    assert facility._reach()["ok"] is True

    monkeypatch.setenv("PSAT_EXPORT_DIR", str(tmp_path / "missing"))
    missing = facility._reach()
    assert missing["ok"] is False and "PSAT_EXPORT_DIR" in missing["error"]

    class Offline:
        def status(self):
            return {"reachable": False, "why": "FLEX offline"}

    monkeypatch.setattr(instrument, "connect", lambda: Offline())
    offline = facility._reach()
    assert offline["ok"] is False and offline["error"] == "FLEX offline"


def test_second_coffee_display_matches_export_and_mdb_loading():
    # Live numeric capture. CSV sample labels and DB name redacted, line endings normalized.
    fixture = Path(__file__).parent / "data/record-28.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    records = data["captures"]
    assert [r["command"] for r in records] == ["1"] + [f"70{i}" for i in range(1, 9)]
    assert all(r["reply"] == "K" for r in records)
    report = display.compare(records, data["csv"].encode())
    assert report["csv_record"] == data["record"] == 28
    assert report["all_compared_values_match"]
    assert report["loading_factor"] == round(data["loading_factor_mdb"], 4)
    decoded = display.decode(records)
    assert len(decoded["channels"]) == 50 and len(decoded["peaks"]) == 1
    assert decoded["size_percent_slots"] == [{"size_um": 0, "percentile": 0}] * 10
