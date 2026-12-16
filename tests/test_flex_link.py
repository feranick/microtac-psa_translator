"""Exercise the commissioning script without opening a Windows device."""
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

probe = Path(__file__).resolve().parents[1] / "tools" / "flex_link.py"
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
    records = [json.loads(line) for line in report.read_text().splitlines()]
    assert [r["action"] for r in records] == ["ports", "pair"] + (["ping"] if answer else [])
    assert client.write.call_count == (2 if answer else 1)
    assert all(r["ok"] for r in records)
