"""W1 replay only. No instrument imports or port access."""
from contextlib import nullcontext
from io import StringIO
from types import SimpleNamespace

import pytest

from tools.coffee_ids import frames, send


@pytest.mark.parametrize("value", ["", " x", "x ", "x\r", "x\n", "a" * 31, "µ"])
def test_reject_invalid_identifiers(value):
    with pytest.raises(ValueError):
        frames("title", "sample", value)


@pytest.mark.parametrize("reply", [b"L", b"N", b"E", b"", b"K"])
def test_identifiers_stop_without_retry(reply):
    writes = []
    port = SimpleNamespace(device="COM5", serial_number="test")
    pilot = SimpleNamespace(list_ports=SimpleNamespace(comports=lambda: [port]),
                            eligible=lambda p: True, open_port=lambda name: nullcontext(port))

    def exchange(sender, receiver, packet):
        writes.append(packet)
        return b"K" if len(writes) == 1 else reply

    pilot.exchange = exchange
    packets = frames("title", "sample", "id")
    with pytest.raises(ValueError):
        send(pilot, "wrong", packets, StringIO())
    assert not writes
    if reply == b"K":
        send(pilot, "test", packets, StringIO())
        assert writes == [b"1", b"0title", b"8sample", b"9id"]
    else:
        with pytest.raises(RuntimeError):
            send(pilot, "test", packets, StringIO())
        assert writes == [b"1", b"0title"]
