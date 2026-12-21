"""studies.py: the study format: what a chat may ask, how it is checked, how long it takes.

A request is {name: study}. last_result and result read FLEX exports in both modes.
Keep wait and move for simulation and the labt approval and cancellation tests.
"""
from __future__ import annotations

import math
import re

from . import config, database

SIM_ONLY = ("wait", "move")
EXPORT_KINDS = ("last_result", "result")
# ExportData includes other users' records. No per-user provenance is available yet.
ADMIN_KINDS = ("diagnostics", "list_sops", "current_sop", "display_result") + EXPORT_KINDS + database.KINDS
KINDS = SIM_ONLY + ADMIN_KINDS
DEFAULT_KINDS = ("wait",)                   # what a facility user may run until an admin allows more
GO_AHEAD_KINDS = ("move",)                  # a person allows these first, at the PC (or in the chat if allowed)
# What a chat gets of the results (labt's compact): lists over 30 items cut to 30 evenly spaced ones, unless named here
# (tables: every row counts), by key ("table") or dotted path ("results.*.peaks"); CUT_IN_CHAT "series" cuts only
# lists of numbers, of rows of numbers or of records of numbers, whatever their names (instront 2026.12.12).
WHOLE_IN_CHAT = ("channels", "peaks", "sops", "std_volume_pct", "setzero_flux", "run_flux", "standard_edges_um", "skipped_databases")
CUT_IN_CHAT = "all"
# A line of this instrument's own after labt's reporting note, in every `instrument` and `study_status` answer
# (labt 2026.12.16.1: chats linked values of their own accord despite the instructions; the note travels with them).
REPORTING = ""
# This instrument's own reporting rules, as bullets ("- ..."), put after the template's in the MCP server's instructions
# (its software's names and units, what never to rename): write them here, not in mcp_server.py, so the template's
# own bullets merge at each `copier update` (labt 2026.12.16.2).
REPORTING_RULES = ""

FORMAT = {
    "kinds": {
        "wait": {"seconds": "how long (0.1 to the profile's study_minutes_max)", "example": {"kind": "wait",
                                                                                           "seconds": 2}},
        "move": {"to_mm": "where to (|to_mm| <= the profile's move_max_mm); a person allows it first (the go-ahead)",
                 "example": {"kind": "move", "to_mm": 1.5}},
        "last_result": {"what": "Read the newest FLEX CSV by filename timestamp. Historical data only.",
                        "channels": "optional boolean, default false. Include all 50 size rows in µm and percent",
                        "example": {"kind": "last_result"}},
        "result": {"what": "Read one FLEX CSV again, even if a newer result exists.",
                   "source": "exact filename returned by last_result, without folders",
                   "channels": "optional boolean, default false. Include all 50 size rows in µm and percent",
                   "example": {"kind": "result", "source": "MTData_16_12_2026_12_41_15.csv", "channels": True}},
        "dat_search": {
            "what": "Find dry Sync DAT exports. Each file is a snapshot. Repeated acquisitions are possible.",
            "match": "optional text in filename, title, sample IDs, particle or SOP",
            "from_date": "optional YYYY-MM-DD inclusive", "to_date": "optional YYYY-MM-DD inclusive",
            "offset": "continue with next_offset", "limit": "1 to 25, default 10",
            "example": {"kind": "dat_search"}},
        "dat_result": {
            "what": "Read diagnostics, graphic statistics, peaks, settings and percentiles from one DAT.",
            "source": "exact DAT basename from dat_search", "sha256": "digest from the same match",
            "channels": "optional boolean for 72 native volume values and 50 standard edges",
            "perspective": "optional volume, area or number on standard 72-entry data. Includes estimated_peaks and plot. Set channels=true for table.",
            "detectors": "optional boolean for both 87-value detector arrays",
            "example": {"kind": "dat_result", "source": "Example.DAT", "sha256": "use dat_search digest"}},
        "database_search": {
            "what": "Search archived FLEX MDBs newest acquisition first. Check search_complete and skipped_databases.",
            "match": "optional case-insensitive substring in database, title, sample IDs, SOP, particle or carrier",
            "application": "optional wet or dry",
            "database": "optional exact MDB basename", "from_date": "optional YYYY-MM-DD inclusive local",
            "to_date": "optional YYYY-MM-DD inclusive local", "limit": "1 to 25, default 10",
            "offset": "start at 0, continue with next_offset",
            "example": {"kind": "database_search", "match": "coffee"}},
        "database_result": {
            "what": "Read one archived run. Use all three identity fields from one database_search match.",
            "database": "exact MDB basename", "run_data_id": "positive integer", "sha256": "snapshot digest",
            "perspective": "optional volume, area or number on standard 72-entry data. Includes estimated_peaks and plot. Set channels=true for table.",
            "detectors": "optional boolean. Include archived setzero and run flux arrays when available",
            "channels": "optional boolean. Include native volume and reconstructed passing rows when supported.",
            "example": {"kind": "database_result", "database": "Example.MDB", "run_data_id": 27,
                        "sha256": "replace with sha256 from database_search", "channels": True}},
        "list_sops": {"what": "Search a saved FLEX chooser snapshot. Current SOP and live list unknown.",
                      "match": "optional case-insensitive substring. Omit for all saved names",
                      "example": {"kind": "list_sops", "match": "coffee"}},
        "current_sop": {"what": "Read Base SOP, User Modified and saved names from the open Measurement SOP "
                                "window through the psat desktop session. Report both fields with observation time.",
                        "example": {"kind": "current_sop"}},
        "display_result": {"what": "Read the idle Sync display with Remote Control active and dialogs closed. "
                                   "Sequential readings have no record ID. For identified results use last_result.",
                           "channels": "optional boolean, default false. Include all 50 rows",
                           "example": {"kind": "display_result"}},
        "diagnostics": {"what": "Read backend availability. File access cannot establish analyzer readiness.",
                        "example": {"kind": "diagnostics"}},
    },
    "conventions": ("A request is {name: study}; studies run in `order` (run_studies' list of the names), else in "
                    "the order the names arrive, which on the way from a chat may be sorted alphabetically (ftirt, "
                    "2026-12-11): give order whenever it matters."),
}


def _num(v) -> bool:
    """A real, finite number: not a bool, not NaN or Infinity (JSON from a chat can carry them, and every comparison
    with NaN is false, so `s < 0.1` and `s > max` both let it through: instront, ftirt, 2026-12-12)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def describe(kind: str | None = None, allowed_kinds=None) -> dict:
    """FORMAT filtered by facility policy (`allowed_kinds`) and optional `kind` (single or comma-separated)."""
    all_kinds = FORMAT["kinds"]
    avail = [k for k in all_kinds if (allowed_kinds is None or k in allowed_kinds)
             and (config.simulated() or k not in SIM_ONLY)]
    extra: dict = {}
    if kind:
        req = [x.strip() for x in re.split(r"[,\s]+", str(kind)) if x.strip()]
        picked = [k for k in req if k in avail]
        unknown = [k for k in req if k not in avail]
        kinds_out = {k: all_kinds[k] for k in picked}
        extra["all_kinds"] = avail
        if unknown:
            extra["unknown_kinds"] = unknown
    else:
        kinds_out = {k: all_kinds[k] for k in avail}
    if config.simulated() and "database_result" in kinds_out:
        import hashlib
        example = kinds_out["database_result"]["example"]
        digest = hashlib.sha256((database.root() / "database.json").read_bytes()).hexdigest()
        kinds_out = {**kinds_out, "database_result": {**kinds_out["database_result"],
                                                     "example": {**example, "sha256": digest}}}
    if config.simulated() and "dat_result" in kinds_out:
        import hashlib
        from . import dat
        example = {**kinds_out["dat_result"]["example"], "sha256": hashlib.sha256(dat.example()).hexdigest()}
        kinds_out = {**kinds_out, "dat_result": {**kinds_out["dat_result"], "example": example}}
    conventions = FORMAT["conventions"]
    if any(k in avail for k in EXPORT_KINDS):
        conventions += (" Export studies return source, sha256, record, acquired_local, sample IDs, summary, "
                        "percentiles_um and peaks. ID 2 cannot verify SOP. Compare hashes on reread.")
    if config.simulated():
        conventions += " Simulation only. wait and move exercise the request system."
    return {"kinds": kinds_out, **extra, "conventions": conventions}


def estimate_s(study: dict) -> float:
    k = study.get("kind")
    if k == "wait":
        return float(study.get("seconds") or 0)
    if k == "move":
        return 2.0
    if k == "current_sop":
        return 25.0
    if k == "display_result":
        return 30.0
    if k in database.KINDS:
        return 10.0
    if k in ADMIN_KINDS:
        return 1.0
    return 0.0


def check(name: str, study, prof: dict) -> list[str]:
    """Every error in one study, each saying the fix."""
    if not isinstance(study, dict):
        return [f"{name}: a study is an object with a kind ({', '.join(KINDS)})"]
    k = study.get("kind")
    if k not in KINDS or (k in SIM_ONLY and not config.simulated()):
        avail = [x for x in KINDS if config.simulated() or x not in SIM_ONLY]   # the simulator's kinds only in sim
        return [f"{name}: kind {k!r} is not one of {', '.join(avail)}. See study_format for supported studies"]
    lim = prof["limits"]
    errors = []
    if k == "wait":
        s = study.get("seconds")
        if not _num(s) or s < 0.1:
            errors.append(f"{name}: seconds: a finite number, at least 0.1")
        elif s > lim["study_minutes_max"] * 60:
            errors.append(f"{name}: seconds {s:g} is over the longest study ({lim['study_minutes_max']:g} min): "
                          "split it")
    if k == "move":
        to = study.get("to_mm")
        if not _num(to):
            errors.append(f"{name}: to_mm: a finite number (mm)")
        elif abs(to) > lim["move_max_mm"]:
            errors.append(f"{name}: to_mm {to:g} is beyond {lim['move_max_mm']:g} mm (the profile's move_max_mm)")
    if k in database.KINDS:
        return [f"{name}: {msg}" for msg in database.check(study)]
    if k == "list_sops":
        keys = {"kind", "match"}
        if not isinstance(study.get("match", ""), str) or len(study.get("match", "")) > 128:
            errors.append(f"{name}: match must be a string of up to 128 characters")
    elif k in EXPORT_KINDS or k == "display_result":
        from .exports import timestamp
        keys = {"kind", "channels"}
        if not isinstance(study.get("channels", False), bool):
            errors.append(f"{name}: channels must be true or false")
        if k == "display_result" and not config.simulated():
            endpoint = prof.get("display", {})
            if not (endpoint.get("port") and endpoint.get("serial")):
                errors.append(f"{name}: administrator must verify and configure the display port and serial")
        if k == "result":
            keys.add("source")
            try:
                timestamp(study.get("source"))
            except ValueError:
                errors.append(f"{name}: source must be an exact MTData filename returned by last_result")
    else:
        keys = {"wait": {"kind", "seconds"}, "move": {"kind", "to_mm"},
                "diagnostics": {"kind"}, "current_sop": {"kind"}}[k]
    extra = set(study) - keys
    if extra:
        errors.append(f"{name}: unknown keys {', '.join(sorted(extra))} (study_format lists each kind's)")
    return errors


def order_errors(studies: dict, order) -> list:
    """`order`, when given: every study's name once, nothing else (ftirt 2026.12.11.49)."""
    if order is None or order == []:
        return []
    if not isinstance(order, list) or not all(isinstance(n, str) for n in order):
        return ["order: a list of the studies' names"]
    errs = []
    if len(set(order)) != len(order):
        errs.append("order: each name once")
    missing, extra = [n for n in studies if n not in order], [n for n in order if n not in studies]
    if missing:
        errs.append(f"order: missing {', '.join(missing)}")
    if extra:
        errs.append(f"order: no study named {', '.join(extra)}")
    return errs


def validate(studies, prof: dict, order=None) -> dict:
    """{ok, studies: {name: {ok, kind, errors, estimate_s}}, order, minutes, errors}. order: the names in the order
    they run (a chat's {name: study} may reach psat with its names sorted); else the order they came in."""
    if not isinstance(studies, dict) or not studies:
        return {"ok": False, "studies": {}, "order": [], "minutes": 0, "errors": ["studies: {name: study}, at least one"]}
    oerr = order_errors(studies, order)
    requested = [s.get("kind") for s in studies.values() if isinstance(s, dict)]
    if "current_sop" in requested and "display_result" in requested:
        oerr.append("Read current_sop and display_result separately. Close the SOP window before display_result.")
    out, total = {}, 0.0
    for name, s in studies.items():
        errs = check(name, s, prof)
        est = estimate_s(s) if isinstance(s, dict) else 0
        total += est
        out[name] = {"ok": not errs, "kind": s.get("kind") if isinstance(s, dict) else None, "errors": errs,
                     "estimate_s": round(est, 1)}
    return {"ok": all(r["ok"] for r in out.values()) and not oerr, "studies": out,
            "order": list(order) if order and not oerr else list(studies),
            "minutes": round(total / 60.0, 2), "errors": oerr}


def question_text(names: list[str], studies: dict) -> str:
    """The go-ahead's question: what will move or open, and how far. TEMPLATE: the PSA's own words."""
    where = ", ".join(f"{n} to {studies[n].get('to_mm')} mm" for n in names)
    return (f"psat will move the PSA ({where}). Is the way clear, and may it move? Answer yes or no.")
