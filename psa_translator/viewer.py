"""viewer.py: what `psat view` draws, the PSA's data, live (labt's view window: lab_translator.viewer).

The window is labt's, beside the session window (Start > psat > psat view): each second it calls collect()
and draws what it returns. This file is the project's own from the start: `copier update` never overwrites it.

collect() -> {"title": str, "unit": str (y), "x_label": str (default "nm"),
              "series": [{"name": str, "x": [float], "y": [float]}, ...],
              "points": int, "expected": int | None, "live": bool, "time": "HH:MM:SS", "note": str?, "file": str?}

"live" with "expected": the window says "n of N points (measuring)". **Read only, from files**: what a request wrote
(its results in the request's folder), a record the bridge keeps while a study runs; never the instrument or
FLEX (as the session window's Panel.rows). It runs in the view window's own process, in a thread there.
duettat's is an example (duetta_translator/viewer.py: live from its record of the instrument's data channel, else the
newest spectrum CSV).
"""
from __future__ import annotations

import time

NO_DATA = {"title": "no data yet", "series": [], "points": 0, "expected": None, "live": False}
_LAST: dict = {}        # the newest export's (name, size, mtime) and what collect() drew from it


def collect() -> dict:
    """The newest FLEX export in the export folder (PSAT_EXPORT_DIR; the simulator's own in sim), as last_result reads
    it: its 50 channels, %Chan and % Pass against size (psa_translator.plot, the same series as its plot page).

    Files only: FLEX writes the export after a measurement; the window never asks FLEX or the analyzer. A measurement
    shows once FLEX has exported it ("live" stays false: there is no record of points arriving). No export: "no
    data yet", with why. An export being written raises (read_result's own check): the window keeps the last drawing.
    """
    from . import config
    from .exports import _select, read_result
    from .plot import X_LABEL, UNIT, series, title

    folder = config.export_dir()
    try:
        newest = _select(folder, None)        # last_result's own choice: the newest by FLEX's name
    except OSError:
        return {**NO_DATA, "note": f"cannot read the export folder {folder}"}
    except ValueError as ex:
        return {**NO_DATA, "note": str(ex)}
    st = newest.stat()
    key = (newest.name, st.st_size, st.st_mtime_ns)
    if _LAST.get("key") != key:
        res = read_result(folder, newest.name, channels=True)
        _LAST.update(key=key, data={
            "title": title(res), "unit": UNIT, "x_label": X_LABEL, "series": series(res["channels"]),
            "points": len(res["channels"]), "expected": None, "live": False,
            "time": time.strftime("%H:%M:%S", time.localtime(st.st_mtime)),
            "note": f"acquired {res['acquired_local'].replace('T', ' ')}" + (" (simulated)" if res.get("simulated")
                                                                              or config.simulated() else ""),
            "file": res["source"]})
    return dict(_LAST["data"])
