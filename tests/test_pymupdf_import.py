"""PDF ingest imports `pymupdf`, not its deprecated `fitz` alias (#860).

pymupdf 2.x still ships `fitz` as a shim that warns on import and is due to be
removed; on the release that removes it, these ingest paths would fail with a
`ModuleNotFoundError` that reads as a dependency problem on a Dependabot bump.
"""

from __future__ import annotations

import contextlib
import sys
import warnings
from pathlib import Path
from types import SimpleNamespace

import pytest

pymupdf = pytest.importorskip("pymupdf")

from minerva.corpus.split_platon_werke import split_platon_werke  # noqa: E402
from minerva.corpus_extract import extract_pdf  # noqa: E402


@pytest.fixture
def one_page_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "one.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Die Eule der Minerva.")
    doc.save(path)
    doc.close()
    return path


def _fitz_warnings(run) -> list[str]:
    # `fitz` warns once, at import: evict it so a cached import from earlier
    # in the session cannot hide a call site that still uses it.
    sys.modules.pop("fitz", None)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        # Only the import is under test: a stub `work` may fail later.
        with contextlib.suppress(Exception):
            run()
    return [str(w.message) for w in caught if "fitz" in str(w.message)]


def test_extract_pdf_reads_text_without_importing_fitz(one_page_pdf: Path):
    text: list[str] = []
    assert _fitz_warnings(lambda: text.append(extract_pdf(one_page_pdf))) == []
    assert "Minerva" in text[0]


def test_split_platon_werke_does_not_import_fitz(one_page_pdf: Path):
    work = SimpleNamespace(corpus="plato", lang="deu", title="Werke")
    assert _fitz_warnings(lambda: list(split_platon_werke(one_page_pdf, work))) == []
