"""psat: lets LLM-based tools run the PSA (Microtrac PSA), on labt (lab_translator)."""
__version__ = "2026.12.18.1"           # YYYY.MM.DD.N; the tag the same


def _installing() -> bool:
    """psat's setup is replacing this installation's files (installer/psat.nsi writes psat-installing in
    the install folder for that minute): a psat started meanwhile ends at once, before loading anything that would
    hold a file the setup is writing (phnt, 2026-12-02: the Claude app started its server again over SSH). A marker
    older than 15 minutes is a setup that did not finish: ignored. With a pip install nobody writes it."""
    import os
    import sys
    import time
    try:
        return time.time() - os.path.getmtime(os.path.join(os.path.dirname(sys.prefix), "psat-installing")) < 900
    except OSError:
        return False


if _installing():
    import sys as _sys
    if _sys.stderr:                     # None under pythonw
        _sys.stderr.write("psat is being updated on this PC: try again in a minute\n")
    raise SystemExit(75)
