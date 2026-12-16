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


def check(args):
    if os.environ.get("PSAT_MODE", "").strip().lower() not in ("", "instrument"):
        raise ValueError("This probe requires instrument mode and real Windows ports.")
    ports = list_ports.comports()
    if args.action == "ports":
        return {"ok": True, "ports": [{"name": p.device, "serialloom": eligible(p)} for p in ports]}

    names = [args.psat] if args.action == "ping" else [args.flex, args.psat]
    if len(set(names)) != len(names):
        raise ValueError("Use two distinct ports for the virtual pair.")
    for name in names:
        matches = [p for p in ports if p.device == name]
        if len(matches) != 1 or not eligible(matches[0]):
            raise ValueError(f"{name} is reserved, missing or not identifiable as SerialLoom. Check ports.")

    with open_port(args.psat) as client:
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
    args = parser.parse_args(argv)
    if args.action == "guided":
        return guided()
    result = run_check(args)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
