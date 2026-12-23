"""Batch 14i-bis: scripture-cite follow-ups.

* #1007 — Renan's OCR misread a Roman chapter's last ``i`` as ``l``
  (``il``, ``vill``, ``xxxviil``). 14i refused those tokens. They are now
  repaired, and the cite is emitted as ``rule_weak`` so llm-verify judges
  the guess.
* #1008 — ``_LEXICON`` numbered ``Regum`` as Kings and ``Reg`` as Samuel.
  In the Vulgate convention this table serves, both mean Samuel.
* #1009 — Spinoza's chapter-first cites with no verse
  (``ex cap. 1 Exodi``) were undetected.

Every case below is a passage from the live corpus, trimmed.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import Candidate, ChunkInfo, apply_rules_to_chunk
from minerva.refs.rules.scripture_cite._base import _repair_roman
from minerva.refs.rules.scripture_cite.lexicon import _LEXICON, _LEXICON_SPINOZA


def _cands(text: str, *, author: str, lang: str) -> list[Candidate]:
    chunk = ChunkInfo(chunk_id="c1", author=author, work="W", lang=lang, section=None, text=text)
    return [
        c
        for c in apply_rules_to_chunk(chunk)
        if c.target_author in {"Sacy", "Vulgate", "King James Bible"}
    ]


def _renan(text: str) -> list[tuple[str | None, str]]:
    return [(c.target_locator, c.source_method) for c in _cands(text, author="Renan", lang="fra")]


def _spinoza(text: str) -> list[str | None]:
    return [c.target_locator for c in _cands(text, author="Spinoza", lang="lat")]


# ════════════════════════════════════════════════════════════════════
# #1007 — repair the l-for-i misread
# ════════════════════════════════════════════════════════════════════


class TestRepairRoman:
    @pytest.mark.parametrize(
        ("token", "value"),
        [("il", 2), ("vil", 7), ("vill", 8), ("xxxviil", 38), ("xxl", 21), ("XIIL", 13)],
    )
    def test_a_trailing_l_for_i_is_repaired(self, token: str, value: int) -> None:
        assert _repair_roman(token) == value

    @pytest.mark.parametrize(
        "token",
        [
            "xvviii",  # not the l-for-i shape
            "l",  # a real numeral, 50: never touched
            "xl",  # canonical 40: no repair needed, so none offered
            "ll",  # nothing before the l-run to anchor it
            "12",
        ],
    )
    def test_anything_else_is_not_repaired(self, token: str) -> None:
        assert _repair_roman(token) is None

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            # Each of these was refused by 14i (#807).
            ("voir Jér., xxxviil. 4, et la suite", "Jer 38:4"),
            ("voir Jér., vil, 23, et la suite", "Jer 7:23"),
            ("le droit (Deut., xxil, 1-4; Exode, xxiii, 4-5)", "Deut 22:1"),
            ("ville édomite (Deut., il, 8, Asion-Gaber)", "Deut 2:8"),
            ("II Sam., vill,9 et suiv.", "2Sam 8:9"),
        ],
    )
    def test_renan_repaired_chapters_bind_as_rule_weak(self, text: str, locator: str) -> None:
        assert _renan(text)[0] == (locator, "rule_weak")

    def test_a_well_formed_chapter_is_still_strong(self) -> None:
        assert _renan("Jér., l, 38") == [("Jer 50:38", "rule_strong")]

    @pytest.mark.parametrize("text", ["Ex., xvviii, 39-40", "Jér., cil. 11"])
    def test_an_unrepairable_token_is_still_refused(self, text: str) -> None:
        assert _renan(text) == []

    def test_a_repair_the_canon_refuses_is_dropped(self) -> None:
        # Deuteronomy 28 has 69 verses in the Hebrew and 68 in Sacy.
        assert _renan("Deut., xxvill, 70") == []

    def test_a_repaired_chapter_is_read_as_the_hebrew_numbers_it(self) -> None:
        # Hebrew 28:69 is Sacy's 29:1 (#1050).
        assert _renan("Deut., xxvill, 69") == [("Deut 29:1", "rule_weak")]

    def test_hobbes_latin_matthew(self) -> None:
        # "castellum quod contra vos est" is Matt 21:2.
        cands = _cands("Matth. xxl. 2, 3) : castellum quod", author="Hobbes", lang="lat")
        assert [(c.target_locator, c.source_method) for c in cands] == [("Matt 21:2", "rule_weak")]


# ════════════════════════════════════════════════════════════════════
# #1008 — Vulgate-convention Kings
# ════════════════════════════════════════════════════════════════════


class TestVulgateRegum:
    @pytest.mark.parametrize(
        ("key", "book"),
        [
            ((None, "Regum"), "1 Samuel"),
            (("I", "Regum"), "1 Samuel"),
            (("II", "Regum"), "2 Samuel"),
            (("III", "Regum"), "1 Kings"),
            (("IV", "Regum"), "2 Kings"),
            (("1", "Regum"), "1 Samuel"),
            (("2", "Regum"), "2 Samuel"),
            (("3", "Regum"), "1 Kings"),
            (("4", "Regum"), "2 Kings"),
        ],
    )
    def test_regum_numbers_as_reg_does(self, key: tuple[str | None, str], book: str) -> None:
        assert _LEXICON[key] == book
        assert _LEXICON[(key[0], "Reg")] == book

    @pytest.mark.parametrize(
        ("key", "book"),
        [((None, "Regum"), "1 Kings"), (("1", "Regum"), "1 Kings"), (("II", "Regum"), "2 Kings")],
    )
    def test_spinoza_keeps_the_hebrew_kings(self, key: tuple[str | None, str], book: str) -> None:
        assert _LEXICON_SPINOZA[key] == book


# ════════════════════════════════════════════════════════════════════
# #1009 — Spinoza's chapter-first cites without a verse
# ════════════════════════════════════════════════════════════════════


class TestSpinozaChapterFirst:
    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("fuit, ut patet ex cap. 1 Exodi, ubi ratio non levis", "Exod 1"),
            ("et Tamar, quam cap. 38 Genesis historicus sic narrare", "Gen 38"),
            ("non videt, in cap. 2 Judicum ex v. 6 novum Historicum", "Judg 2"),
            ("irrepsisse in cap. 2. Hezrae : nam v. 64. traditur", "Ezra 2"),
            # The ordinal after the book.
            ("Praeterea cap. 7 Samuël. 2 in libr. 1 Paralip. cap. 17", "2Sam 7"),
            # The ordinal before `cap.`.
            ("commentaria in lib. I. cap. 8. Paralip.) quod Hezras", "1Chr 8"),
        ],
    )
    def test_the_chapter_is_read(self, text: str, locator: str) -> None:
        assert _spinoza(text)[0] == locator

    def test_a_verse_that_follows_still_wins(self) -> None:
        assert _spinoza("ut convincitur ex cap. 13 Deut. et cap. 24 v. 24 Matthaei") == [
            "Deut 13",
            "Matt 24:24",
        ]

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            # Chapter, then verse, then book: found while measuring #1009.
            ("ut ex cap. 7 v. 1 Exodi colligitur", "Exod 7:1"),
            ("ideo Salomon cap. 21 v. 15 Prov. ait, Justum", "Prov 21:15"),
            ("Deum propitium habentur cap. 34 v. 6 Exodi) te Deum", "Exod 34:6"),
            ("vers. 6 et cap. 13 v. 2 Hoseae. Et sic", "Hos 13:2"),
        ],
    )
    def test_chapter_then_verse_then_book(self, text: str, locator: str) -> None:
        assert _spinoza(text) == [locator]

    def test_an_impossible_verse_in_that_order_is_refused(self) -> None:
        # Job 29 has 25 verses. Spinoza's sentence is Job 28:28, "the fear
        # of the Lord, that is wisdom"; the canon refuses rather than guess.
        assert _spinoza("Deinde ex cap. 29 v. 28 Jobi constat, Deum") == []

    def test_maimonides_laws_of_kings_is_not_scripture(self) -> None:
        assert _spinoza("hoc enim Maimonides cap. 8 Regum lege 11 aperte his verbis") == []
