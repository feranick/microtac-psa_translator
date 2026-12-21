import pytest

from psa_translator import api, mcp_server, perspective as P


@pytest.mark.parametrize("basis,first", [("volume", 50), ("area", 33.33), ("number", 11.11)])
def test_diameter_weighting_and_edge_conventions(basis, first):
    # A 2:1 ratio of diameters gives 1:2 area and 1:8 number for equal volumes.
    v = [0.0]*72
    v[29] = v[33] = 50
    info, rows = P.calculate(v, basis)
    assert info["basis"] == basis and len(rows) == 50
    assert rows[29]["channel_pct"] == first
    assert rows[29]["retained_pct"] == first
    assert rows[29]["passing_pct"] == 100
    assert rows[33]["passing_pct"] == pytest.approx(100-first)
    assert rows[33]["retained_pct"] == 100
    assert all(a["lower_edge_um"] == b["size_um"] for a,b in zip(rows, rows[1:]))
    assert all(x["retained_pct"]+x["passing_pct"]-x["channel_pct"] == pytest.approx(100) for x in rows)
    assert sum(x["channel_pct"] for x in rows) == pytest.approx(100)
    estimated = list(info["estimated_percentiles_um"].values())
    assert estimated == sorted(estimated)


def test_rounded_centers_and_guardrails():
    assert [P.center(i) for i in (10, 18, 32, 34)] == [228.2, 57.06, 5.04, 3.57]
    v = [0.0]*72
    v[42] = 100
    assert "warning" in P.calculate(v, "number")[0]
    for invalid in (v[:70], [0]*71+[100], [float("nan")]+v[1:], [0]*72):
        with pytest.raises(ValueError):
            P.calculate(invalid, "area")
    with pytest.raises(ValueError, match="tied"):
        P.calculate([40.006,40.006,19.988]+[0]*69, "volume")


@pytest.mark.parametrize("kind,basis", [("database_result","number"), ("dat_result","area")])
def test_projection_through_mcp(kind, basis):
    study = api.study_format()["format"]["kinds"][kind]["example"]
    original = mcp_server.run_studies({"original":study})["results"]["original"]
    calculated = {**study, "perspective":basis, "channels":True}
    result = mcp_server.run_studies({"curve":calculated})["results"]["curve"]
    assert result["complete"] and result["plot_file"] and len(result["channels"]) == 50
    assert result["projection"]["basis"] == basis
    for key in ("percentiles", "peaks", "summary_um", "sha256"):
        assert original[key] == result[key]
    assert not api.validate_request({"bad":{**study, "perspective":"intensity"}})["ok"]
