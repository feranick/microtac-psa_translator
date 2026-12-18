"""psat's plots (2026.12.17.1): the plot page of last_result, result and display_result, and the view window, show
FLEX's 50 channels exactly as exported, under FLEX's names and units, and only as files (never FLEX)."""
from pathlib import Path

from lab_translator import plotpage, viewer as V

from psa_translator import api, config, viewer
from psa_translator.exports import read_result
from test_plotpage import _yes_until_finished          # the template's: waits, answering any go-ahead yes


def _export():
    return read_result(config.export_dir(), None, channels=True)


def _finished(studies):
    st = _yes_until_finished(api.run_studies(studies, wait_s=0, inline=True))
    assert st["state"] == "finished", st
    return st


def test_plot_page_holds_every_channel_as_exported(chat_answers):
    st = _finished({"r": {"kind": "last_result"}})
    res = st["results"]["r"]
    assert res["plot_file"] == "r/plot.html" and "channels" not in res and "plot" not in res
    page = api.STORE.find(st["request"]) / res["plot_file"]
    assert plotpage.problems(page) == []
    d = plotpage.data_of(page.read_text(encoding="utf-8"))
    ex = _export()
    assert [s["name"] for s in d["series"]] == ["%Chan", "% Pass"] and d["x_label"] == "Size(um)"
    by_size = sorted(ex["channels"], key=lambda c: c["size_um"])
    assert d["series"][0]["x"] == [c["size_um"] for c in by_size]
    assert d["series"][0]["y"] == [c["channel_pct"] for c in by_size]
    assert d["series"][1]["y"] == [c["passing_pct"] for c in by_size]
    assert ex["source"] in page.read_text(encoding="utf-8")            # the meta names the export


def test_channels_true_keeps_them_in_the_answer_too(chat_answers):
    res = _finished({"r": {"kind": "result", "source": _export()["source"], "channels": True}})["results"]["r"]
    assert len(res["channels"]) == 50 and res["plot_file"] == "r/plot.html"


def test_display_result_has_a_page(chat_answers):
    st = _finished({"d": {"kind": "display_result"}})
    res = st["results"]["d"]
    assert "channels" not in res and res["plot_file"] == "d/plot.html", res
    assert plotpage.problems(api.STORE.find(st["request"]) / res["plot_file"]) == []


def test_view_window_shows_the_newest_export():
    d = viewer.collect()
    assert V.problems(d) == []
    ex = _export()
    assert d["file"] == ex["source"] and d["points"] == 50 and d["live"] is False
    assert [s["name"] for s in d["series"]] == ["%Chan", "% Pass"]
    assert d["series"][1]["y"] == [c["passing_pct"] for c in sorted(ex["channels"], key=lambda c: c["size_um"])]


def test_view_window_without_exports_says_so(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "export_dir", lambda: Path(tmp_path))
    d = viewer.collect()
    assert V.problems(d) == [] and d["series"] == [] and "No MTData CSV" in d["note"]


def test_view_window_cache_distinguishes_export_folders(monkeypatch, tmp_path):
    import os
    from psa_translator import exports
    monkeypatch.setattr(exports.time, "sleep", lambda _: None)
    src = config.export_dir() / "MTData_16_12_2026_12_41_15.csv"
    raw = src.read_bytes()
    d1, d2 = tmp_path / "dir1", tmp_path / "dir2"
    d1.mkdir()
    d2.mkdir()
    f1 = d1 / src.name
    f2 = d2 / src.name
    f1.write_bytes(raw)
    f2.write_bytes(raw.replace(b"Example  ground  coffee", b"Another  ground  coffee"))
    assert f1.read_bytes() != f2.read_bytes()
    st = f1.stat()
    os.utime(f2, ns=(st.st_atime_ns, st.st_mtime_ns))
    assert f1.stat().st_size == f2.stat().st_size
    monkeypatch.setattr(config, "export_dir", lambda: d1)
    first = viewer.collect()
    monkeypatch.setattr(config, "export_dir", lambda: d2)
    second = viewer.collect()
    assert "Example ground coffee" in first["title"] and "Another ground coffee" in second["title"]
