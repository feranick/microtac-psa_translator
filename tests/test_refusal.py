"""An unknown kind is refused with the kinds that exist, as the release's installer check expects
("kind 'jump' is not one of"), and without the simulator's own kinds on the instrument (2026.12.16.5)."""
from psa_translator import config, studies

LIMITS = {"limits": {"study_minutes_max": 60}}


def test_unknown_kind_names_the_kinds_in_sim(monkeypatch):
    monkeypatch.setattr(config, "simulated", lambda: True)
    (err,) = studies.check("bad", {"kind": "jump"}, LIMITS)
    assert "kind 'jump' is not one of" in err
    assert "wait" in err and "last_result" in err


def test_unknown_kind_hides_sim_kinds_on_the_instrument(monkeypatch):
    monkeypatch.setattr(config, "simulated", lambda: False)
    (err,) = studies.check("bad", {"kind": "jump"}, LIMITS)
    assert "kind 'jump' is not one of" in err
    assert "wait" not in err and "move" not in err
    (err,) = studies.check("w", {"kind": "wait", "seconds": 1}, LIMITS)
    assert "kind 'wait' is not one of" in err and ", wait" not in err
    (err,) = studies.check("bad", "not-a-dict", LIMITS)
    assert "wait" not in err and "move" not in err and "last_result" in err
