"""instrument.py: the PSA itself: the few verbs psat needs, and a simulator behind the same verbs.

TEMPLATE: this is the instrument's part, written for the PSA (GUIDE.md, "Finding the control surface"):
`Instrument` is what every study uses, and nothing else talks to the instrument. Keep it small: a few verbs, each
one read back after it acts (never assume a setting took), each one stoppable where the instrument allows
(`stopped()` is checked while it waits). `Simulated` answers the same verbs from a file, so the whole project runs
and is tested with no instrument (`PSAT_MODE=sim`).

Two ways to it. `local()`: the instrument as this process reaches it directly (its SDK, its software's scripting);
the bridge's verbs call this one, in the desktop session where FLEX runs. `connect()`: what the CLI, the
MCP server and the runner use: `local()` when FLEX answers from any session (an SDK), else an object whose
methods call the bridge's verbs (bridge.Link). A bridge verb never calls `connect()`: in a bridge translator that
is the bridge itself (instront, 2026-12-12).

Rebuild `Simulated` from the first probe (`psat probe`): the same names, units and error shapes the software
returned (instront: "KiloNewtons", not "Kilonewtons"). Every finding at the instrument becomes simulator behaviour
and a test that fails without its fix (`sim_stop_leaves` below is ftirt's: OMNIC's Collect window left open by a STOP).
"""
from __future__ import annotations

import time

from lab_translator import store

from . import config


class Stopped(Exception):
    """STOP arrived while the instrument acted."""


class Instrument:
    """The verbs psat uses. TEMPLATE: implement them for the PSA (its SDK, its software's scripting, or its
    user interface as the last resort), each reading back what it did."""

    VOLATILE = ("time", "live.*")   # TEMPLATE: snapshot keys that change by themselves (readings, clocks): ignored
    #                                  when the runner compares the instrument before and after a request

    def status(self) -> dict:
        """The instrument now: whether it can be reached ({reachable, why}), and what `instrument` shows."""
        raise NotImplementedError

    def snapshot(self) -> dict:
        """Everything readable about the instrument, as its software shows it: every setting and state, read only.
        The runner reads it before a request and again after it, and reports what still differs (a side effect of
        the software's own stop: ftirt's open Collect window, the range a stopped alignment left at 5500); the admin's
        `diagnostics` kind returns it. TEMPLATE: every value the software's screens show, by their names there."""
        return self.status()

    def dialogs(self) -> list:
        """The software's open modal dialogs, by their titles ("Smart Accessory Change"): while one is open nothing
        that changes the instrument is sent (the runner refuses to start, the bridge refuses tier 1-2 verbs), since a
        command could go into the dialog. TEMPLATE: list them (UI Automation, the software's own API)."""
        return []

    def database(self, study, stopped):
        from .database import execute
        return execute(study, stopped)

    def result(self, source: str | None, channels: bool) -> dict:
        from .exports import read_result
        return {"simulated": config.simulated(),
                **read_result(config.export_dir(), source, channels=channels)}

    def display_result(self, channels: bool, stopped) -> dict:
        from .display import read
        return read(channels=channels, stopped=stopped)

    def list_sops(self, match: str) -> dict:
        from .sops import list_sops
        path = config.sop_snapshot()
        if not path.is_file():
            raise ValueError("No saved SOP list. Ask the administrator to configure PSAT_SOP_SNAPSHOT")
        return {"simulated": config.simulated(), **list_sops(path, match)}

    def wait(self, seconds: float, stopped) -> dict:
        """The placeholder study kind `wait`: TEMPLATE: replace with the instrument's own measurement."""
        raise NotImplementedError

    def move(self, to_mm: float, stopped) -> dict:
        """The placeholder study kind `move`, something a person must allow first (the go-ahead): TEMPLATE."""
        raise NotImplementedError

    def stop_now(self) -> None:
        """Stop what the instrument is doing at once (STOP), where it can."""

    def restore(self, before: dict) -> dict:
        """Put back the set-up a request changed (the request's last step, however it ended). before: the snapshot
        taken before the request. TEMPLATE: put back each setting that can be set; the runner then compares."""
        return {}


class ExportReader(Instrument):
    """Historical files, explicit display queries and readback of the open SOP window."""

    def current_sop(self) -> dict:
        from .bridge import Link
        link = Link()
        hb = link.heartbeat()
        if not hb.get("alive") or hb.get("mode") != "instrument":
            raise RuntimeError("Live SOP unknown. Open the psat session in the FLEX desktop first.")
        answer = link.call("current_sop", timeout_s=25)
        if answer.get("simulated") is not False:
            raise RuntimeError("Live SOP unknown. The bridge did not confirm instrument mode.")
        return answer

    def status(self) -> dict:
        from .database import root
        folder = root()
        available = config.export_dir().is_dir()
        from . import profile
        endpoint = profile.load()["display"]
        return {"reachable": None, "simulated": False, "exports_available": available,
                "database_dir_available": bool(folder and folder.is_absolute() and folder.is_dir()),
                "display_configured": bool(endpoint.get("port") and endpoint.get("serial")),
                "sop_snapshot_available": config.sop_snapshot().is_file(),
                "why": "Status checks configuration only. Analyzer readiness and FLEX dialog state unknown.",
                "warnings": [] if available else ["Check PSAT_EXPORT_DIR on the PSA PC."]}

    def snapshot(self) -> dict:
        return {**self.status(), "export_dir": str(config.export_dir())}


class Simulated(Instrument):
    """The same verbs, answered from out/sim_instrument.json: any computer, no instrument."""

    def current_sop(self) -> dict:
        import json
        from . import sops
        state = self._state()
        if not state.get("chooser_open", True):
            raise RuntimeError("Live SOP unknown. Check the open Measurement SOP window in FLEX.")
        read = sops.current({"base_sop": state.get("base_sop", "CAFFE"),
                             "user_modified": state.get("user_modified", True),
                             "observed_at": "2026-12-16T13:11:19-05:00",
                             "lists": json.loads(config.sop_snapshot().read_bytes())})
        return {**read, "source": "simulated SOP chooser", "simulated": True}

    def _path(self):
        return config.out_dir() / "sim_instrument.json"

    def _state(self) -> dict:
        return {"position_mm": 0.0, **(store.read_json(self._path()) or {})}

    def _write(self, **changes) -> None:
        self._path().parent.mkdir(parents=True, exist_ok=True)
        store.write_json(self._path(), {**self._state(), **changes})

    def status(self) -> dict:
        st = self._state()
        return {"reachable": True, "why": "simulated", "simulated": True, "position_mm": st["position_mm"]}

    def snapshot(self) -> dict:
        st = {k: v for k, v in self._state().items() if not k.startswith("sim_")}
        return {"reachable": True, "time": time.time(), **st}

    def dialogs(self) -> list:
        return list(self._state().get("dialogs") or [])

    def _stopped(self, why: str):
        leaves = self._state().get("sim_stop_leaves")
        if leaves:                            # the software's own stop changing something else (a test sets it)
            self._write(**leaves)
        raise Stopped(why)

    def wait(self, seconds: float, stopped) -> dict:
        end = time.monotonic() + float(seconds)
        while time.monotonic() < end:
            if stopped():
                self._stopped("STOP while waiting")
            time.sleep(min(0.1, max(0.0, end - time.monotonic())))
        return {"waited_s": float(seconds)}

    def move(self, to_mm: float, stopped) -> dict:
        start = self._state()["position_mm"]
        steps = 10
        for k in range(1, steps + 1):
            if stopped():
                self._stopped("STOP during the move")
            pos = start + (float(to_mm) - start) * k / steps
            self._write(position_mm=round(pos, 6))
            time.sleep(0.02)
        return {"position_mm": self._state()["position_mm"]}          # read back, as the real one must

    def restore(self, before: dict) -> dict:
        if "position_mm" in before:                         # what the runner set; nothing else (as a real one)
            self._write(position_mm=before["position_mm"])
        return {"position_mm": self._state()["position_mm"]}


def local() -> Instrument:
    """The instrument as this process reaches it directly (the bridge's verbs, `psat probe`), or the simulator.
    TEMPLATE: return the real one here (its SDK, its software's scripting, UI Automation)."""
    if config.simulated():
        return Simulated()
    return ExportReader()


def close() -> None:
    """Release what local() holds, once the bridge stopped (labt's Host calls it): a one-client API's connection
    (instront: Bluehill's, held by the bridge's helper, kept every other client out). TEMPLATE: close the connection
    local() keeps; nothing to do for the simulator."""


def connect() -> Instrument:
    """The instrument for the CLI, the MCP server and the runner. TEMPLATE: `local()` when FLEX answers from
    any session (an SDK); else an Instrument whose methods call the bridge (bridge.Link().call(verb, args))."""
    return local()
