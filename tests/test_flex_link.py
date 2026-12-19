"""Exercise the commissioning script without opening a Windows device."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

probe = Path(__file__).resolve().parents[1] / "psa_translator" / "flex_link.py"
spec = importlib.util.spec_from_file_location("flex_link", probe)
flex_link = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flex_link)


@pytest.fixture
def link(monkeypatch):
    monkeypatch.setenv("PSAT_MODE", "instrument")
    ports = [SimpleNamespace(device=f"COM{n}", vid=0x1209, pid=1, serial_number=f"SL{n:010X}")
             for n in (1, 2, 5, 6, 7, 8)]
    ports[-2].serial_number = None
    ports[-1].vid = 0x0403
    monkeypatch.setattr(flex_link.list_ports, "comports", lambda: ports)
    devices = {"COM5": MagicMock(), "COM6": MagicMock()}
    for port in devices.values():
        port.__enter__.return_value = port
        port.in_waiting = 0
        port.write.return_value = 1
    factory = MagicMock(side_effect=lambda name, **kwargs: devices[name])
    monkeypatch.setattr(flex_link.serial, "Serial", factory)
    return factory, devices["COM5"], devices["COM6"]


def test_list_and_rejections_never_open_a_port(link, monkeypatch, capsys):
    factory, _, _ = link
    assert flex_link.main(["ports"]) == 0
    assert [p["name"] for p in json.loads(capsys.readouterr().out)["ports"] if p["serialloom"]] == ["COM5", "COM6"]
    for name in ("COM1", "com2", "COM7", "COM8", "COM9", "loop://", "COM05"):
        assert flex_link.main(["pair", name, "COM6"]) == 1
    assert flex_link.main(["pair", "com5", "COM5"]) == 1
    monkeypatch.setenv("PSAT_MODE", "sim")
    assert flex_link.main(["ping", "COM6"]) == 1
    factory.assert_not_called()


def test_pair_checks_both_directions(link):
    _, peer, client = link
    peer.read.return_value = b"1"
    client.read.return_value = b"!"
    assert flex_link.main(["pair", "com5", "COM6"]) == 0
    client.write.assert_called_once_with(b"1")
    peer.write.assert_called_once_with(b"!")
    peer.__exit__.assert_called_once()
    client.__exit__.assert_called_once()


def test_busy_peer_closes_client_before_any_write(link):
    factory, _, client = link
    factory.side_effect = [client, flex_link.serial.SerialException("port busy")]
    assert flex_link.main(["pair", "COM5", "COM6"]) == 1
    client.write.assert_not_called()
    client.__exit__.assert_called_once()


def test_wrong_pair_stops_after_first_failed_direction(link):
    _, peer, _ = link
    peer.read.return_value = b""
    assert flex_link.main(["pair", "COM5", "COM6"]) == 1
    peer.write.assert_not_called()


@pytest.mark.parametrize("reply", [b"K", b"D", b"L", b"N", b"E", b"", b"1", b"\xff"])
def test_one_unterminated_ping_even_on_local_control_or_timeout(link, capsys, reply):
    factory, _, client = link
    client.read.return_value = reply
    assert flex_link.main(["ping", "com6"]) == (0 if reply == b"K" else 1)
    assert json.loads(capsys.readouterr().out)["ok"] == (reply == b"K")
    factory.assert_called_once()
    assert factory.call_args.args == ("COM6",)
    assert factory.call_args.kwargs["inter_byte_timeout"] is None
    assert factory.call_args.kwargs["timeout"] > 2
    client.write.assert_called_once_with(b"1")
    client.read.assert_called_once_with(1)
    client.__exit__.assert_called_once()


def test_pending_data_prevents_ping(link):
    _, _, client = link
    client.in_waiting = 1
    assert flex_link.main(["ping", "COM6"]) == 1
    client.write.assert_not_called()


def test_table_capture_only_uses_the_verified_virtual_endpoint(link, capsys):
    factory, _, client = link
    args = ["tables", "COM6", "SL0000000006"]
    assert flex_link.main(["tables", "COM6", "SL0000000005", "701"]) == 1
    factory.assert_not_called()
    for invalid in (["4"], ["R"], ["709"], ["701", "701"], ["701", "7094"], []):
        assert not flex_link.capture_tables(client, invalid)["ok"]
    client.write.assert_not_called()
    capsys.readouterr()
    client.write.side_effect = len
    client.read.side_effect = [b"K", b"K", b"\r", b"\n", b"1", b".", b"5", b"\r", b"\n", b"", b"L"]
    assert flex_link.main(args + ["701", "702", "703"]) == 1
    records = json.loads(capsys.readouterr().out)["captures"]
    assert records[1]["payload"] == "\r\n1.5\r\n"
    assert records[2]["reply"] == "L"
    assert [c.args[0] for c in client.write.call_args_list] == [b"1", b"7\x01", b"7\x02"]


def test_table_capture_matches_serial_case_insensitively(link):
    _, _, client = link
    client.write.side_effect = len
    client.read.side_effect = [b"K", b"K", b"\r\n1.5\r\n", b""]
    assert flex_link.main(["tables", "COM6", "sl0000000006", "701"]) == 0


@pytest.mark.parametrize("reply", [b"D", b"N", b"E", b"L", b"S", b"", b"K"])
def test_no_followup_after_failure_or_empty_table(link, reply):
    _, _, client = link
    client.write.side_effect = len
    client.read.side_effect = [b"K", reply, b""]
    assert not flex_link.capture_tables(client, ["701", "702"])["ok"]
    assert client.write.call_count == 2


def test_table_capture_preserves_framing(link):
    _, _, client = link
    client.write.side_effect = len
    client.read.side_effect = [b"K", b"K", b"\r\n1", b"\r", b"\n", b"", b"K", b"\r\n2\r\n", b""]
    out = flex_link.capture_tables(client, ["705", "706"])
    assert out["ok"]
    assert [r.get("payload") for r in out["captures"]] == [None, "\r\n1\r\n", "\r\n2\r\n"]
    assert [r["tx_hex"] for r in out["captures"]] == ["31", "37 05", "37 06"]


def test_table_capture_stops_on_pending_traffic(link):
    _, _, client = link
    client.in_waiting = 1
    assert not flex_link.capture_tables(client, ["705"])["ok"]
    client.write.assert_not_called()


def test_wire_bytes_match_sync_capture():
    captures = json.loads((probe.parent / "sim/sync_display.json").read_text(encoding="utf-8"))
    assert flex_link.TABLES == {c["command"]: bytes.fromhex(c["tx_hex"]) for c in captures if c["command"] != "1"}


def test_display_workflow_stops_on_partial_numeric_frame(link):
    from psa_translator import api, display, profile
    factory, _, client = link
    assert not api.validate_request({"read": {"kind": "display_result"}})["ok"]
    profile.set_value("display", {"port": "COM6", "serial": "SL0000000005"})
    with pytest.raises(ValueError, match="identity"):
        display.read(channels=False, stopped=lambda: False)
    factory.assert_not_called()
    profile.set_value("display.serial", "SL0000000006")
    client.write.side_effect = len
    client.read.side_effect = [b"K", b"K", b"\r\n1\r\n2\r\n", b""]
    with pytest.raises(ValueError, match="field count"):
        display.read(channels=False, stopped=lambda: False)
    assert client.write.call_count == 2


def test_complete_display_workflow_on_recorded_frames(link):
    from psa_translator import display, profile
    _, _, client = link
    profile.set_value("display", {"port": "COM6", "serial": "SL0000000006"})
    client.write.side_effect = len
    recorded = json.loads((probe.parent / "sim/sync_display.json").read_text(encoding="utf-8"))
    frames = [b"K"]
    for r in recorded:
        if "payload" in r:
            frames.extend([b"K", r["payload"].encode(), b""])
    client.read.side_effect = frames
    result = display.read(channels=False, stopped=lambda: False)
    assert not result["simulated"] and "channels" not in result
    assert result["channel_count"] == 50 and result["record"] is None
    assert [c.args[0] for c in client.write.call_args_list] == [b"1", *flex_link.TABLES.values()]


def test_stop_before_next_table(link):
    _, _, client = link
    client.read.return_value = b"K"
    result = flex_link.capture_tables(client, ["701"], stopped=lambda: client.write.called)
    assert not result["ok"] and "Cancelled" in result["detail"]
    client.write.assert_called_once_with(b"1")


def test_stop_while_waiting_for_reply_polls_in_slices_and_leaves_late_byte(link):
    _, _, client = link
    client.write.side_effect = len
    timeouts = []

    def slow_read(n):
        timeouts.append(client.timeout)
        return b""

    client.read.side_effect = slow_read
    checks = iter([False, False, False, True])
    result = flex_link.capture_tables(client, ["701"], stopped=lambda: next(checks))
    assert not result["ok"] and "Cancelled" in result["detail"]
    assert client.write.call_count == 1
    assert timeouts and all(0 < t <= flex_link.STOP_POLL_S for t in timeouts)
    assert result["captures"] == [{"command": "1", "tx_hex": "31"}]
    # A late reply byte from FLEX remains unread and is refused by the next request (F1).
    client.in_waiting = 1
    next_run = flex_link.capture_tables(client, ["701"])
    assert not next_run["ok"] and "Pending traffic" in next_run["detail"]
    assert client.write.call_count == 1


def test_reply_timeout_with_stopped_hook_still_expires(link, monkeypatch):
    _, _, client = link
    client.write.side_effect = len
    client.read.return_value = b""
    now = [0.0]

    def fake_monotonic():
        now[0] += 2.5
        return now[0]

    monkeypatch.setattr(flex_link.time, "monotonic", fake_monotonic)
    result = flex_link.capture_tables(client, ["701"], stopped=lambda: False)
    assert not result["ok"] and "No reply within 6 seconds" in result["detail"]
    assert client.write.call_count == 1


def test_stop_mid_payload_preserves_partial_bytes_and_keeps_quiet_timeout(link):
    _, _, client = link
    client.write.side_effect = len
    payload_timeouts = []
    chunks = iter([b"K", b"K", b"\r\n1.5", b"\r\n", b""])
    stop_now = [False]

    def scripted_read(n):
        chunk = next(chunks)
        if chunk == b"\r\n1.5":
            payload_timeouts.append(client.timeout)
            stop_now[0] = True
        return chunk

    client.read.side_effect = scripted_read
    result = flex_link.capture_tables(client, ["701", "702"], stopped=lambda: stop_now[0])
    assert not result["ok"] and "Cancelled" in result["detail"]
    assert payload_timeouts == [flex_link.QUIET_TIMEOUT_S]
    assert result["captures"][-1]["payload"] == "\r\n1.5"
    assert [c.args[0] for c in client.write.call_args_list] == [b"1", b"7\x01"]


def test_stop_after_quiet_interval_skips_validation_and_next_selector(link):
    _, _, client = link
    client.write.side_effect = len
    stop_now = [False]
    chunks = iter([b"K", b"K", b"\r\n1.5\r\n", b""])

    def scripted_read(n):
        chunk = next(chunks)
        if chunk == b"":
            stop_now[0] = True
        return chunk

    client.read.side_effect = scripted_read
    validated = []
    result = flex_link.capture_tables(client, ["701", "702"], stopped=lambda: stop_now[0],
                                      validate=validated.append)
    assert not result["ok"] and "Cancelled" in result["detail"]
    assert result["captures"][-1]["payload"] == "\r\n1.5\r\n"
    assert validated == []
    assert [c.args[0] for c in client.write.call_args_list] == [b"1", b"7\x01"]


@pytest.mark.parametrize("answer", ["", "PING"])
def test_guided_mode_requires_separate_ping_and_logs_results(link, monkeypatch, tmp_path, answer):
    _, peer, client = link
    peer.read.return_value = b"1"
    client.read.side_effect = [b"!", b"K"]
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setattr(flex_link.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    answers = iter(["COM5", "COM6", "PAIR", answer, ""])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    assert flex_link.main(["guided"]) == 0
    report, = (tmp_path / "PSA FLEX Link").glob("*.jsonl")
    records = [json.loads(line) for line in report.read_text(encoding="utf-8").splitlines()]
    assert [r["action"] for r in records] == ["ports", "pair"] + (["ping"] if answer else [])
    assert client.write.call_count == (2 if answer else 1)
    assert all(r["ok"] for r in records)
