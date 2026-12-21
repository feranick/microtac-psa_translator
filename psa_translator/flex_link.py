"""Standalone Windows check for a SerialLoom virtual pair and FLEX Remote Control.

Run with pySerial 3.5. See docs/serialloom.md before opening either port.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
from serial.tools import list_ports


REPLIES = {
    b"K": "FLEX acknowledged the check",
    b"D": "FLEX is outside live measurement",
    b"L": "Local control at FLEX. Stop and leave the operator in control.",
    b"N": "FLEX did not accept the check",
    b"E": "Error at FLEX. Check the desktop and FLEX log.",
    b"": "No reply within 6 seconds",
}


def eligible(port) -> bool:
    # SerialLoom 0.5.1 uses a shared test VID/PID. Check the parent serial too.
    return bool(re.fullmatch(r"COM(?:[3-9]|[1-9][0-9]+)", port.device)
                and (port.vid, port.pid) == (0x1209, 0x0001)
                and re.fullmatch(r"SL[0-9A-F]{10}", port.serial_number or "", re.I))


def open_port(name):
    # A USB interval timeout can expire before FLEX's first byte (about 2 s).
    return serial.Serial(name, baudrate=115200, bytesize=8, parity="N", stopbits=1,
                         timeout=6, write_timeout=2, inter_byte_timeout=None,
                         xonxoff=False, rtscts=False, dsrdtr=False)


def exchange(sender, receiver, data):
    if sender.in_waiting or (sender is not receiver and receiver.in_waiting):
        raise ValueError("Unexpected traffic before the check. Verify the pair is idle.")
    if sender.write(data) != len(data):
        raise OSError(f"Incomplete write on {sender.port}")
    reply = receiver.read(1)
    if receiver.in_waiting:
        raise ValueError(f"Extra bytes on {receiver.port}. Check routing and other clients.")
    return reply


# Labels are for the CLI only. FLEX converts the unsigned selector byte to decimal.
# Selector 9 reads zeta data and is outside this Sync probe.
TABLES = {f"70{i}": bytes((0x37, i)) for i in range(1, 9)}
REPLY_TIMEOUT_S = 6.0
STOP_POLL_S = 0.2
QUIET_TIMEOUT_S = 0.6
PAYLOAD_TIMEOUT_S = 6.0


def _read_reply(client, *, stopped=None, timeout_s: float = REPLY_TIMEOUT_S, poll_s: float = STOP_POLL_S) -> bytes:
    """Read FLEX's single-byte reply; when `stopped` is given, poll in short slices so STOP acts within ~0.2 s."""
    if not stopped:
        client.timeout = timeout_s
        return client.read(1)
    deadline = time.monotonic() + timeout_s
    while True:
        if stopped():
            raise ValueError("Cancelled while waiting for FLEX reply")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return b""
        client.timeout = min(poll_s, remaining)
        reply = client.read(1)
        if reply:
            return reply


def capture_tables(client, selectors, *, stopped=None, validate=None):
    """One link check, then bounded read requests. Never retry a failed exchange."""
    records = []
    try:
        if not selectors or any(s not in TABLES for s in selectors) or len(set(selectors)) != len(selectors):
            raise ValueError("Choose distinct Sync selectors from 701 through 708")
        for command in ("1", *selectors):
            if stopped and stopped():
                raise ValueError("Cancelled before next display request")
            start = time.monotonic()
            data = b"1" if command == "1" else TABLES[command]
            record = {"command": command, "tx_hex": data.hex(" ")}
            records.append(record)
            if client.in_waiting:
                raise ValueError("Pending traffic before command")
            if client.write(data) != len(data):
                raise OSError("Incomplete command write")
            reply = _read_reply(client, stopped=stopped)
            record.update(reply=reply.decode("ascii", "backslashreplace"),
                          elapsed_s=round(time.monotonic() - start, 3))
            if reply != b"K":
                raise ValueError(REPLIES.get(reply, "Unexpected reply"))
            if command == "1":
                if client.in_waiting:
                    raise ValueError("Extra bytes after ping")
                continue
            # No frame length is documented. Preserve raw text and stop at a quiet interval.
            client.timeout = QUIET_TIMEOUT_S
            buf = bytearray()
            deadline = time.monotonic() + PAYLOAD_TIMEOUT_S
            while True:
                if stopped and stopped():
                    if buf:
                        record["payload"] = buf.decode("ascii", "backslashreplace")
                    raise ValueError("Cancelled during display data capture")
                block = client.read(min(65536 - len(buf), client.in_waiting or 1))
                if not block:
                    break
                buf.extend(block)
                if len(buf) >= 65536 or time.monotonic() >= deadline:
                    raise ValueError("Data exceeded capture bound")
            record["payload"] = buf.decode("ascii", "backslashreplace")
            if stopped and stopped():
                raise ValueError("Cancelled during display data capture")
            if not buf.startswith(b"\r\n") or not buf.endswith(b"\r\n"):
                raise ValueError("Expected CR LF before and after data")
            if not buf.strip() or any(c not in (9, 10, 13) and not 32 <= c < 127 for c in buf):
                raise ValueError("Empty or unexpected data after K")
            if validate:
                validate(record)
    except (ValueError, OSError) as exc:
        return {"ok": False, "detail": str(exc), "captures": records}
    return {"ok": True, "captures": records}


def check(args, *, stopped=None, validate=None):
    if os.environ.get("PSAT_MODE", "").strip().lower() not in ("", "instrument"):
        raise ValueError("This probe requires instrument mode and real Windows ports.")
    ports = list_ports.comports()
    if args.action == "ports":
        return {"ok": True, "ports": [{"name": p.device, "serialloom": eligible(p)} for p in ports]}

    names = [args.flex, args.psat] if args.action == "pair" else [args.psat]
    if len(set(names)) != len(names):
        raise ValueError("Use two distinct ports for the virtual pair.")
    for name in names:
        matches = [p for p in ports if p.device == name]
        if len(matches) != 1 or not eligible(matches[0]):
            raise ValueError(f"{name} is reserved, missing or not identifiable as SerialLoom. Check ports.")
        if args.action == "tables" and (matches[0].serial_number or "").upper() != str(args.serial or "").upper():
            raise ValueError("SerialLoom endpoint identity mismatch")

    with open_port(args.psat) as client:
        if args.action == "tables":
            return capture_tables(client, args.selectors, stopped=stopped, validate=validate)
        if args.action == "pair":
            with open_port(args.flex) as peer:
                # Both handles must be ours before writing. Never queue a synthetic K.
                if exchange(client, peer, b"1") != b"1":
                    raise ValueError("psat to FLEX side failed")
                if exchange(peer, client, b"!") != b"!":
                    raise ValueError("FLEX side to psat failed")
            return {"ok": True, "pair": names, "detail": "Both directions passed"}

        start = time.monotonic()
        reply = exchange(client, client, b"1")
        return {"ok": reply == b"K", "port": args.psat, "reply": reply.decode("ascii", "backslashreplace"),
                "elapsed_s": round(time.monotonic() - start, 3),
                "detail": REPLIES.get(reply, "Unexpected reply. Check the virtual pair.")}


def run_check(args):
    try:
        return check(args)
    except (OSError, ValueError) as exc:
        return {"ok": False, "detail": str(exc)}


def guided():
    """Start menu entry. Keep the two writes as separate operator decisions."""
    if not os.environ.get("LOCALAPPDATA") or not sys.stdin.isatty():
        print("Use guided mode in a Windows console. For scripts use ports, pair or ping.")
        return 1
    folder = Path(os.environ["LOCALAPPDATA"]) / "PSA FLEX Link"
    report = folder / datetime.now().strftime("link-%Y%m%d-%H%M%S-%f.jsonl")

    def step(action, **ports):
        result = run_check(argparse.Namespace(action=action, **ports))
        print(json.dumps(result, indent=2))
        with report.open("a", encoding="utf-8") as log:
            log.write(json.dumps({"time": datetime.now().astimezone().isoformat(), "action": action,
                                  **ports, **result}) + "\n")
        return result

    print("PSA FLEX Link  |  SerialLoom virtual pair")
    try:
        folder.mkdir(parents=True, exist_ok=True)
        listing = step("ports")
        if not listing["ok"]:
            return 1
        available = [p["name"] for p in listing["ports"] if p["serialloom"]]
        if len(available) < 2:
            print("Start SerialLoom, create a Virtual pair and reopen this test.")
            return 1
        print("Check the running virtual pair in SerialLoom. Close FLEX before testing both ends.")
        print("Available: " + ", ".join(available))
        flex = input("FLEX end (e.g. COM5): ").strip().upper()
        psat = input("psat end (e.g. COM6): ").strip().upper()
        if input(f"Type PAIR to test {flex} and {psat}, or Enter to cancel: ").strip().upper() != "PAIR":
            return 1
        if not step("pair", flex=flex, psat=psat)["ok"]:
            return 1
        print(f"\nOpen FLEX. In Hardware Configuration > Remote Control choose {flex}, 115200, CR LF.")
        print("Open live measurement, choose Tools > Enable Remote Control, then wait for FLEX to be idle.")
        if input(f"Type PING to send one ASCII 1 on {psat}, or Enter to finish: ").strip().upper() != "PING":
            return 0
        return 0 if step("ping", psat=psat)["ok"] else 1
    except OSError as exc:
        print(f"Cannot save the report: {exc}")
        return 1
    finally:
        if report.exists():
            print(f"\nReport: {report}")
        input("Press Enter to close.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("guided", help="walk through both checks and save a Windows test report")
    actions.add_parser("ports", help="list ports without opening them")
    pair = actions.add_parser("pair", help="test both ends with FLEX closed")
    pair.add_argument("flex", type=str.upper, help="virtual port for FLEX")
    pair.add_argument("psat", type=str.upper, help="virtual port for psat")
    ping = actions.add_parser("ping", help="send one ASCII 1 to FLEX and wait for K")
    ping.add_argument("psat", type=str.upper, help="virtual port for psat")
    tables = actions.add_parser("tables", help="capture display data with FLEX idle on a known record")
    tables.add_argument("psat", type=str.upper)
    tables.add_argument("serial", help="expected SerialLoom serial of the probe endpoint")
    tables.add_argument("selectors", nargs="+", choices=TABLES)
    args = parser.parse_args(argv)
    if args.action == "guided":
        return guided()
    result = run_check(args)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
