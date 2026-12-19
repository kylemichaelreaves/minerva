"""#787: the MDZ Republic downloader must not write a partial hOCR as if it
were complete.

The splitter anchors on `MDZ_PAGE` markers and the marginal Stephanus
numbers, so a page dropped here silently drops its Stephanus range from the
German Republic. The script now does what `_zeno.run_works` does: a failed
page withholds the file (a good dump on disk survives), names the page, and
exits 1 unless `--allow-partial`.
"""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

PERSEUS = Path(__file__).resolve().parents[1] / "perseus"


@pytest.fixture
def mdz(monkeypatch):
    monkeypatch.syspath_prepend(str(PERSEUS))
    for name in ("download_plato_schleiermacher_mdz", "_download"):
        sys.modules.pop(name, None)
    mod = importlib.import_module("download_plato_schleiermacher_mdz")
    monkeypatch.setattr(mod, "page_count", lambda: 3)
    yield mod
    sys.modules.pop("download_plato_schleiermacher_mdz", None)


def _run(mod, monkeypatch, out: Path, *, failing: set[int], extra: list[str] = ()) -> int:
    def fake_fetch_parallel(urls, **_kw):
        return [
            (u, ConnectionError("timed out") if i in failing else f"<p>{i}</p>")
            for i, u in enumerate(urls, start=1)
        ]

    monkeypatch.setattr(mod, "fetch_parallel", fake_fetch_parallel)
    monkeypatch.setattr(sys, "argv", ["mdz", "--out", str(out), "--delay", "0", *extra])
    return mod.main()


def test_a_failed_page_withholds_the_file_and_exits_nonzero(mdz, monkeypatch, tmp_path, capsys):
    out = tmp_path / "republic.hocr"
    out.write_text("GOOD EARLIER DUMP", encoding="utf-8")
    assert _run(mdz, monkeypatch, out, failing={2}) == 1
    # The good dump already on disk is not overwritten by a partial one.
    assert out.read_text(encoding="utf-8") == "GOOD EARLIER DUMP"
    report = capsys.readouterr().out
    assert "page 2" in report
    assert "--allow-partial" in report


def test_allow_partial_writes_what_it_has(mdz, monkeypatch, tmp_path):
    out = tmp_path / "republic.hocr"
    assert _run(mdz, monkeypatch, out, failing={2}, extra=["--allow-partial"]) == 0
    text = out.read_text(encoding="utf-8")
    assert "MDZ_PAGE: 1 " in text
    assert "MDZ_PAGE: 3 " in text
    assert "MDZ_PAGE: 2 " not in text


def test_a_clean_run_writes_every_page_and_exits_zero(mdz, monkeypatch, tmp_path):
    out = tmp_path / "republic.hocr"
    assert _run(mdz, monkeypatch, out, failing=set()) == 0
    text = out.read_text(encoding="utf-8")
    assert [f"MDZ_PAGE: {i} " in text for i in (1, 2, 3)] == [True, True, True]
