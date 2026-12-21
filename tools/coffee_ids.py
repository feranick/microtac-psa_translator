"""W1 commissioning only. Verify COFFEE and idle FLEX independently before use."""
import argparse
import importlib.util
import json
from pathlib import Path
import time


def frames(title, sample1, sample2):
    result = [b"1"]
    for opcode, value in zip((b"0", b"8", b"9"), (title, sample1, sample2)):
        if not (value.isascii() and value.isprintable() and value == value.strip() and 1 <= len(value) <= 30):
            raise ValueError("Use 1 to 30 printable ASCII characters without edge whitespace")
        result.append(opcode + value.encode("ascii"))
    return result


def send(pilot, expected_serial, packets, log):
    matches = [p for p in pilot.list_ports.comports() if p.device == "COM5"]
    if len(matches) != 1 or not pilot.eligible(matches[0]) or matches[0].serial_number != expected_serial:
        raise ValueError("Expected the reviewed SerialLoom endpoint")
    with pilot.open_port("COM5") as client:
        for packet in packets:
            start = time.monotonic()
            reply = pilot.exchange(client, client, packet)
            event = {"opcode": packet[:1].decode(), "reply_hex": reply.hex(),
                     "seconds": round(time.monotonic() - start, 3)}
            print(json.dumps(event), file=log, flush=True)
            if reply != b"K":
                raise RuntimeError("Unexpected reply. Stop and inspect FLEX. No retry.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("serial", "title", "sample1", "sample2", "log"):
        parser.add_argument(arg)
    args = parser.parse_args()
    packets = frames(args.title, args.sample1, args.sample2)
    spec = importlib.util.spec_from_file_location("pilot", Path(r"C:\Program Files\PSA FLEX Link\flex_link.py"))
    pilot = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(pilot)
    with open(args.log, "x", encoding="utf-8") as log:
        send(pilot, args.serial, packets, log)
