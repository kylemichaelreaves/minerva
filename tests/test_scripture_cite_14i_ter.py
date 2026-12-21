"""Batch 14i-ter: the chapter half of #811's Psalms versification map.

Renan and Spinoza number the Psalms as the Hebrew Bible does; Sacy and
the Vulgate follow the Greek. 14i refused their Psalms 10–147 rather
than bind the neighbouring psalm. They are now renumbered to the target's
psalm and emitted chapter-only: the verse is dropped, because a verse map
cannot be derived from the corpus (the two traditions divide some psalms'
bodies differently, e.g. Vulgate 2:12–13 is KJV 2:12), and Sacy's Psalm
verses are not verses at all (#1027).

Every case below is a passage from the live corpus, trimmed.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import Candidate, ChunkInfo, apply_rules_to_chunk


def _cands(text: str, *, author: str, lang: str) -> list[Candidate]:
    chunk = ChunkInfo(chunk_id="c1", author=author, work="W", lang=lang, section=None, text=text)
    return [c for c in apply_rules_to_chunk(chunk) if c.target_author in {"Sacy", "Vulgate"}]


def _renan(text: str) -> list[str | None]:
    return [c.target_locator for c in _cands(text, author="Renan", lang="fra")]


def _spinoza(text: str) -> list[str | None]:
    return [c.target_locator for c in _cands(text, author="Spinoza", lang="lat")]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        # "My soul thirsts for God": Hebrew 42:3, Vulgate/Sacy 41.
        ("voir Ps. XLII, 3, et", "Ps 41"),
        ("voir Ps. cxviii, 6, et", "Ps 117"),
        # Hebrew 10 is the second half of the Greek 9.
        ("voir Ps. x, 4, et", "Ps 9"),
        ("voir Ps. lxix, 22, et", "Ps 68"),
    ],
)
def test_renan_hebrew_psalms_bind_the_target_chapter(text: str, locator: str) -> None:
    assert _renan(text) == [locator]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        ("ad significandum halitum, ut Psal. 135 v. 17,[heb.] etiam", "Ps 134"),
        ("nisi tandem veram beatitudinem intellexisset (vide Psal. 73). Salomon", "Ps 72"),
        ("Sic etiam Psalmi 51 v. 12-13 [heb.] cor purum crea mihi Deus", "Ps 50"),
    ],
)
def test_spinoza_hebrew_psalms_bind_the_target_chapter(text: str, locator: str) -> None:
    assert _spinoza(text) == [locator]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        ("voir Ps. cxiv, 3, et", "Ps 113"),
        ("voir Ps. cxv, 17-18, et", "Ps 113"),
        # Hebrew 116 is the Greek 114 (vv. 1–9) and 115 (vv. 10–19).
        ("voir Ps. cxvi, 3, et", "Ps 114"),
        ("voir Ps. cxvi, 9, et", "Ps 114"),
        ("voir Ps. cxvi, 10, et", "Ps 115"),
        # Hebrew 147 is the Greek 146 (vv. 1–11) and 147 (vv. 12–20).
        ("voir Ps. cxlvii, 11, et", "Ps 146"),
        ("voir Ps. cxlvii, 12, et", "Ps 147"),
    ],
)
def test_split_psalms_follow_the_verse(text: str, locator: str) -> None:
    assert _renan(text) == [locator]


def test_a_split_psalm_without_a_verse_is_refused() -> None:
    # Hebrew 116 alone is two Greek psalms: no one chapter to bind.
    assert _spinoza("vide Psal. 116. et") == []


def test_a_verse_the_hebrew_psalm_lacks_is_refused() -> None:
    # Hebrew 42 has 12 verses.
    assert _renan("voir Ps. XLII, 30, et") == []


def test_renumbered_cites_are_chapter_only_and_unbound() -> None:
    (cand,) = _cands("voir Ps. XLII, 3, et", author="Renan", lang="fra")
    assert (cand.confidence, cand.source_method, cand.target_chunk_id) == (
        0.75,
        "rule_weak",
        None,
    )


def test_psalms_numbered_alike_keep_their_verse() -> None:
    assert _renan("voir Ps. vi, 6, et") == ["Ps 6:6"]
    assert _spinoza("ut in Psal. 148 v. 6 et") == ["Ps 148:6"]


def test_a_vulgate_numbering_author_is_untouched() -> None:
    # Pascal numbers as the Vulgate does; 117:22 is the cornerstone.
    assert [c.target_locator for c in _cands("Ps. cxvii, 22", author="Pascal", lang="fra")] == [
        "Ps 117:22"
    ]
