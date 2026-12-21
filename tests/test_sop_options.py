import json
from pathlib import Path

import pytest

from tools.audit_sop import PAGES, compare, field, survey

DATA = Path(__file__).parent / "data" / "sop-options-2026-12-21.json"


def test_commissioned_coverage():
    capture = json.loads(DATA.read_text(encoding="utf-8"))
    assert capture["comparison"]["control_count"] == 202
    assert capture["comparison"]["settings_changes"] == []
    assert capture["comparison"]["control_changes"] == []
    assert capture["comparison"]["images_for_review"] == ["Identifiers"]
    assert len(capture["settings"]) == len(PAGES) == 9
    for page, specs in PAGES.values():
        keys = {item.split(":")[0] for item in specs.split()}
        if page == "Perspective":
            keys.add("grid_reference")
        assert set(capture["settings"][page]) == keys
    assert all(k.startswith("identifiers.") for k in capture["saved_last_used"]["differences"])


def test_reject_partial_survey(tmp_path):
    path = tmp_path / "partial"
    path.write_text('["Identifiers"]', encoding="utf-8")
    with pytest.raises(ValueError, match="layout"):
        survey(path)


def test_refuse_stale_choices_and_ambiguous_locations():
    row = dict(kind="COMBOBOX", x=1, y=2, choices=["A", "B"], index=0, text="A", enabled=True)
    assert field([row], "preset:1,2")[1]["value"] == "A"
    for rows in ([], [row, row], [dict(row, index=-1)], [dict(row, text="B")],
                 [dict(row, kind="BUTTON", check=0)], [dict(row, kind="LISTBOX", count=2)]):
        with pytest.raises(ValueError):
            field(rows, "preset:1,2")


def test_changed_controls_and_images_are_reported_separately(monkeypatch):
    def capture(version):
        return {"Timing": 40}, {"Timing": [{"enabled": version == "old"}]}, {"Timing": version}
    monkeypatch.setattr("tools.audit_sop.survey", capture)
    result = compare("old", "new")
    assert result["settings_changes"] == []
    assert result["control_changes"] == result["images_for_review"] == ["Timing"]


def test_hidden_index_requires_observed_absorbing_layout():
    from tools.audit_sop import page_fields

    page, specs = PAGES["2-0"]
    rows = [dict(kind="COMBOBOX", x=x, y=y, text=value, enabled=True, index=0, choices=[value])
            for x, y, value in [(91, 163, "test"), (447, 221, "Absorbing"), (449, 257, "Irregular")]]
    rows.append(dict(kind="EDIT", x=91, y=215, text="test", enabled=True))
    assert page_fields(page, rows, specs)["refractive_index"] == {"value": None, "visible": False}
    rows[1].update(text="Transparent", choices=["Transparent"])
    with pytest.raises(ValueError):
        page_fields(page, rows, specs)
