"""Independent synthetic checks of inferred peak separation and archive study integration."""
import pytest

from psa_translator import api, mcp_server
from psa_translator.perspective import EDGES, estimate_peaks


def peaks(*hundredths):
    assert sum(hundredths) == 10000
    return estimate_peaks(list(hundredths) + [0]*(50-len(hundredths)))


def test_split_at_confirmed_rise_not_at_lowest_bin():
    # The first 0.10-point rise is insufficient. The next bin confirms the new mode.
    rows = peaks(2000, 3200, 400, 410, 440, 2550, 1000)
    assert [p["first_index"] for p in rows] == [0, 4]
    assert [p["share_pct"] for p in rows] == [60.1, 39.9]
    for row in rows:
        high = EDGES[row["first_index"]]
        low = EDGES[row["last_index"]+1]
        assert low < row["diameter_um"] < high
        assert 0 < row["width_um"] <= high-low


def test_small_tail_and_shallow_shoulders():
    assert len(peaks(3000, 2990, 3000, 1010)) == 1
    assert len(peaks(5000, 4950, 0, 50)) == 1
    assert len(peaks(5000, 4750, 0, 250)) == 2


def test_five_isolated_modes_are_in_size_order():
    rows = peaks(2000,0,2000,0,2000,0,2000,0,2000)
    assert len(rows) == 5 and sum(r["share_pct"] for r in rows) == 100
    for i, row in enumerate(rows):
        assert row["diameter_um"] == pytest.approx((EDGES[i*2]*EDGES[i*2+1])**0.5, rel=0.0001)
        assert row["width_um"] > 0


@pytest.mark.parametrize("kind", ["database_result", "dat_result"])
def test_mcp_peak_estimates_are_separate_from_stored_peaks(kind):
    study = api.study_format()["format"]["kinds"][kind]["example"]
    result = mcp_server.run_studies({
        "a": {**study, "perspective":"area"}, "b": {**study, "perspective":"number"}
    })["results"]
    assert result["a"]["peaks"] == result["b"]["peaks"]
    for key in result:
        projected = result[key]["projection"]["estimated_peaks"]
        assert sum(p["share_pct"] for p in projected) == pytest.approx(100)
        assert all(p["width_um"] > 0 for p in projected)
