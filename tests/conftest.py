"""Every test on the simulated instrument, in its own folders (no instrument, any computer)."""
import time

import pytest

import this_instrument
from psa_translator import profile


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("PSAT_MODE", "sim")
    monkeypatch.setenv("PSAT_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PSAT_OUT", str(tmp_path / "out"))
    monkeypatch.setenv("PSAT_FACILITY", str(tmp_path / "facility"))      # not made: single mode
    monkeypatch.delenv("PSAT_PROFILE", raising=False)
    monkeypatch.delenv("PSAT_ACCESS", raising=False)
    from psa_translator.facility import FAC
    FAC.clear_cache()
    return tmp_path


@pytest.fixture()
def chat_answers():
    profile.set_value("operator.chat_answers", True)


def needs(*names):
    """Skip unless tests/this_instrument.py sets each name (None: the instrument has nothing like it)."""
    missing = [n for n in names if getattr(this_instrument, n, None) is None]
    if missing:
        pytest.skip(f"this_instrument.{', '.join(missing)}: None on this instrument")


def until(f, timeout=20.0, every=0.05):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = f()
        if v:
            return v
        time.sleep(every)
    raise AssertionError("timed out")
