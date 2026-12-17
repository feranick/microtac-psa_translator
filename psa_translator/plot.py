"""The size distribution as labt draws it: the plot page of a result (runner) and the view window (viewer).

One function, so both show the same series: FLEX's 50 channels, by size, under FLEX's own names and units
("Size(um)", "%Chan", "% Pass"), every channel as FLEX wrote it (nothing interpolated, rescaled or fitted).
"""
from __future__ import annotations

X_LABEL = "Size(um)"
UNIT = "%"


def series(channels: list[dict]) -> list[dict]:
    """%Chan and % Pass against size, smallest size first (FLEX lists the largest first)."""
    rows = sorted(channels, key=lambda c: c["size_um"])
    x = [c["size_um"] for c in rows]
    return [{"name": "%Chan", "x": x, "y": [c["channel_pct"] for c in rows]},
            {"name": "% Pass", "x": x, "y": [c["passing_pct"] for c in rows]}]


def title(res: dict) -> str:
    """FLEX's Title and record of an export, or what the live display was read from."""
    name = res.get("title") or res.get("source") or "FLEX result"
    return f"{name} (record {res['record']})" if res.get("record") is not None else str(name)


def meta(res: dict) -> dict:
    """What identifies the data under the plot: the export (or the display) it came from, as FLEX named it."""
    keys = (("source", "source"), ("record", "Db Rec#"), ("acquired_local", "acquired (local)"), ("title", "Title"),
            ("sample_id_1", "ID 1"), ("sample_id_2", "ID 2"), ("sha256", "sha256"), ("simulated", "simulated"))
    return {label: str(res[k]) for k, label in keys if res.get(k) is not None}


def of(res: dict) -> dict | None:
    """The result's "plot" (labt's plot page, written by the runner), or None when it has no channels."""
    if not res.get("channels"):
        return None
    # no y label: whether %Chan is by volume, number or area is the SOP's, and the export does not say
    return {"title": title(res), "unit": UNIT, "x_label": X_LABEL,
            "series": series(res["channels"]), "meta": meta(res)}


def with_plot(res: dict, channels: bool) -> dict:
    """A read made with every channel: the plot added, the channels left in the answer only if asked for."""
    out = dict(res)
    p = of(out)
    if p:
        out["plot"] = p
    if not channels:
        out.pop("channels", None)
    return out
