import json

import pytest

from psa_translator import api, database, mcp_server, profile

SEARCH = {"kind": "database_search", "match": "Coffee"}


def test_simulated_search_to_result(tmp_path, monkeypatch):
    monkeypatch.setenv("PSAT_DATABASE_DIR", str(tmp_path))
    out = mcp_server.run_studies({"find": SEARCH})["results"]["find"]
    assert out["simulated"] and out["search_complete"] and out["total"] == 1
    match = out["matches"][0]
    detail = {"kind": "database_result", "channels": True,
              **{k: match[k] for k in ("database", "sha256", "run_data_id")}}
    result = mcp_server.run_studies({"read": detail})["results"]["read"]
    assert result["complete"] and result["simulated"] and result["plot_file"]
    assert len(result["channels"]) == 50 and len(result["std_volume_pct"]) == 72
    assert result["peaks"] and result["settings"]["run_time_s"] == 40
    assert result["acquired_local"].startswith("2026-12-16")
    with pytest.raises(ValueError, match="changed"):
        database.execute({**detail, "sha256": "0"*64}, lambda: False)


@pytest.mark.parametrize("bad", [{"database": "../x.MDB"}, {"database": "C:\\x.MDB"},
                                 {"match": 1}, {"limit": True}, {"limit": 26}, {"offset": -1},
                                 {"from_date": "2026-02-30"}, {"to_date": "2026"},
                                 {"sql": "SELECT *"}, {"from_date": "2026-01-02", "to_date": "2026-01-01"},
                                 {"kind": "database_result", "run_data_id": True}])
def test_bad_database_study(bad):
    assert not api.validate_request({"bad": {**SEARCH, **bad}})["ok"]


def test_search_pagination_and_partial_failure(tmp_path, monkeypatch):
    rows = json.loads((database.root() / "database.json").read_bytes())
    monkeypatch.setenv("PSAT_MODE", "instrument")
    monkeypatch.setenv("PSAT_DATABASE_DIR", str(tmp_path))
    for filename in ("a.MDB", "b.mdb", "bad.MDB", "ignored.txt"):
        (tmp_path / filename).touch()

    def fake_read(path, study):
        if path.name == "bad.MDB":
            raise ValueError
        return "a"*64, rows

    monkeypatch.setattr(database, "read", fake_read)
    profile.set_value("reviewed", True)
    study = {**SEARCH, "limit": 1, "from_date": "2026-12-16", "to_date": "2026-12-16"}
    result = api.run_studies({"find": study}, inline=True)["results"]["find"]
    assert result["total"] == 2 and result["next_offset"] == 1 and not result["search_complete"]
    assert result["skipped_databases"] == ["bad.MDB"]
    second = database.execute({**study, "offset": 1}, lambda: False)
    assert second["matches"][0]["database"] == "b.mdb" and second["next_offset"] is None
    assert database.execute({**SEARCH, "to_date": "2025-12-31"}, lambda: False)["total"] == 0


def test_application_filter():
    assert database.execute({**SEARCH, "application": "wet"}, lambda: False)["total"] == 1
    assert database.execute({**SEARCH, "application": "dry"}, lambda: False)["total"] == 0
    assert not api.validate_request({"bad": {**SEARCH, "application": "either"}})["ok"]
