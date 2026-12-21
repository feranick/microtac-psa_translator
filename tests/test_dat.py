import pytest

from psa_translator import api, dat, database, mcp_server


def test_dat_mcp():
    search = mcp_server.run_studies({"find": {"kind": "dat_search"}})["results"]["find"]
    match, = search["matches"]
    study = {"kind": "dat_result", "source": match["source"], "sha256": match["sha256"],
             "channels": True, "detectors": True}
    row = mcp_server.run_studies({"read": study})["results"]["read"]
    assert row["complete"] and row["acquired_local"] == "2025-01-02T13:02:03"
    assert row["diagnostics"]["rms_residual_fraction"] == 0.012
    assert len(row["std_volume_pct"]) == 72 and len(row["standard_edges_um"]) == 50
    assert len(row["detectors"]["setzero_flux"]) == len(row["detectors"]["run_flux"]) == 87
    with pytest.raises(ValueError, match="changed"):
        database.execute({**study, "sha256": "0"*64}, lambda: False)


@pytest.mark.parametrize("index,value", [(0,"fr"), (27,"0"), (115,"85"), (224,"NaN"),
                                         (348,"69"), (419,"1"), (421,"7"), (625,"other")])
def test_invalid_layout(index, value):
    fields = dat.example().decode().splitlines()
    fields[index] = value
    with pytest.raises(ValueError):
        dat.parse("\n".join(fields).encode())


def test_dat_archive_boundaries(tmp_path, monkeypatch):
    monkeypatch.setenv("PSAT_MODE", "instrument")
    monkeypatch.setenv("PSAT_EXPORT_DIR", str(tmp_path))
    (tmp_path / "a.dat").write_bytes(dat.example())
    (tmp_path / "bad.dat").write_bytes(b"unsupported")
    search = database.execute({"kind":"dat_search", "match":"COFFEE"}, lambda: False)
    assert not search["search_complete"] and search["skipped_count"] == 1
    match, = search["matches"]
    study = {"kind":"dat_result", "source":"a.dat", "sha256":match["sha256"]}
    row = database.execute(study, lambda: False)
    assert "detectors" not in row and "std_volume_pct" not in row
    for change in ({"source":"../a.dat"}, {"source":"C:\\a.dat"}, {"detectors":1}, {"run_data_id":7}):
        assert not api.validate_request({"bad": {**study, **change}})["ok"]


def test_audit_requires_both_traces_and_preserves_perspective_differences(tmp_path):
    from copy import deepcopy
    from tools.audit_dat import audit

    path = tmp_path / "one.dat"
    path.write_bytes(dat.example())
    d = dat.parse(path.read_bytes())
    row = deepcopy(d)
    row.update(database="test.MDB", run_data_id=7)
    row["settings"]["stored_distribution"] = d["distribution"]
    assert audit([path], [row])["counts"]["at_least_one_candidate_passes_all_checks"] == 1
    row["settings"]["stored_distribution"] = "Area"
    row["peaks"][0]["width"] += 1
    result = audit([path], [row])
    assert result["counts"]["matched"] == result["counts"]["no_matching_perspective"] == 1
    assert not result["files_with_agreement"]["peaks"]
    row["detectors"]["setzero_flux"][5] += 1
    assert audit([path], [row])["counts"]["unmatched"] == 1
