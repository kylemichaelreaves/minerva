"""Batch 14x: French books written out in full, and `ch.`-worded chapters.

* #1046 — the French table keyed abbreviations only, so "Exode, xxi, 3"
  and "I Macch., ix, 23" named no book, and its letter class had no `ï`
  or `ë`, so the `Isaïe` and `Joël` entries could never match.
* #1044 — "Juges, ch. xi, 13" and "Ecclésiaste, chap. VIII , vers. 17"
  put a word between the book and the chapter, and no pattern allowed it.

Every case below is a passage from the live corpus, trimmed, unless it
says otherwise.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import Candidate, ChunkInfo, apply_rules_to_chunk


def _cites(text: str, *, author: str = "Renan") -> list[Candidate]:
    chunk = ChunkInfo(chunk_id="c1", author=author, work="W", lang="fra", section=None, text=text)
    return [c for c in apply_rules_to_chunk(chunk) if c.target_author == "Sacy"]


def _locators(text: str, *, author: str = "Renan") -> list[str | None]:
    return [c.target_locator for c in _cites(text, author=author)]


class TestFullBookNames:
    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("Livre de l'alliance, Exode, XXII, 10.", "Exod 22:11"),
            ("Nombres, xxviii, 9. Comp.", "Num 28:9"),
            ("1. Lévit., XXIV, 8;", "Lev 24:8"),
            ("2. Josué, v, 13-15.", "Josh 5:13"),
            ("Cf.Jérém., xxxiv, 18; Démosth.", "Jer 34:18"),
            ("7. Tobie, xii, 15;", "Tob 12:15"),
            ("Parole rapportée dans les Actes, xx, 3.", "Acts 20:3"),
            ("4. Hebr., xiii. 17, 24.", "Heb 13:17"),
        ],
    )
    def test_a_spelled_out_book_is_read(self, text: str, locator: str) -> None:
        assert _locators(text) == [locator]

    @pytest.mark.parametrize(
        ("text", "locator"),
        [("2. Isaïe, XXV, 8;", "Isa 25:8"), ("i. Joël, III, 1 ;", "Joel 2:28")],
    )
    def test_a_name_with_a_diaeresis_is_read(self, text: str, locator: str) -> None:
        assert _locators(text) == [locator]

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("1. I Macch., IX, 23. Cf.", "1Macc 9:23"),
            ("II Macch., v, 23-26;", "2Macc 5:23"),
            ("2. 1 Macch., XVI, 23-24.", "1Macc 16:23"),
            ("cf. II Pétri, ii, 12.", "2Pet 2:12"),
        ],
    )
    def test_a_numbered_book_keeps_its_ordinal(self, text: str, locator: str) -> None:
        assert _locators(text) == [locator]

    @pytest.mark.parametrize(
        "text",
        [
            "1 et suiv. ; Pseudo-Abdias, I, 16",
            "Lin ; l'seudo-Abdias, I, 18",
            "Ascension d'Isaïe, iv, 2",
        ],
    )
    def test_an_apocryphon_named_after_a_prophet_is_not_his_book(self, text: str) -> None:
        assert _locators(text) == []

    def test_pascal_gets_the_names_too(self) -> None:
        assert _locators("déplaisent à Dieu, Amos, v, 21.", author="Pascal") == ["Amos 5:21"]


class TestEsdras:
    """III and IV Esdras are apocryphal books, not Ezra."""

    @pytest.mark.parametrize(
        "text",
        [
            "2. Cf. III Esdras, iv, 3 et suiv.",
            "dans IV Esdr., v, 4 (voir",
            "Notez aussi III Esdras, ch. v, 1 et suiv.",
        ],
    )
    def test_the_apocryphal_books_are_refused(self, text: str) -> None:
        assert _locators(text) == []

    def test_the_first_book_is_ezra(self) -> None:
        assert _locators("I Esdr., x, 8;") == ["Ezra 10:8"]

    def test_the_bare_name_is_ezra_but_weak(self) -> None:
        (cite,) = _cites("1. Esdras, ix, 14")
        assert (cite.target_locator, cite.source_method) == ("Ezra 9:14", "rule_weak")


class TestChapterWord:
    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("2. Gen., ch. xxxiv, en notant", "Gen 34"),
            ("Cf. Juges , ch. xi.", "Judg 11"),
            ("Mémoires de Néhémie (ch. vii). Elle", "Neh 7"),
            ("Cf. I Chron., ch.xxix.", "1Chr 29"),
            ("rapportées par Jean, chapitre viii par exemple", "John 8"),
        ],
    )
    def test_a_chapter_alone_is_weak(self, text: str, locator: str) -> None:
        (cite,) = _cites(text)
        assert (cite.target_locator, cite.source_method) == (locator, "rule_weak")

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("Cf. Juges, ch. xi, 13 et suiv.", "Judg 11:13"),
            ("i. II Rois, ch. XXIII, verset 25.", "2Kgs 23:25"),
            ("2. Néh., ch. X, 28-30; xii, 43.", "Neh 10:28"),
        ],
    )
    def test_a_verse_after_it_is_read(self, text: str, locator: str) -> None:
        (cite,) = _cites(text)
        assert (cite.target_locator, cite.source_method) == (locator, "rule_strong")

    def test_a_number_too_long_for_a_verse_is_not_cut_short(self) -> None:
        # Constructed: a year after the chapter must not read as verse 18.
        assert _locators("Gen., ch. xi, 1885.") == ["Gen 11"]

    def test_an_unnumbered_saint_pierre_names_no_book(self) -> None:
        assert _locators("Saint Pierre, chap. 2 : faux prophètes", author="Pascal") == []


class TestDescartes:
    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("ces paroles de la Sagesse, chap. XIII, où il est dit", "Wis 13"),
            ("et aux Romains, chap. I, il est dit", "Rom 1"),
            ("celui de l’Ecclésiaste, chap. VIII , vers. 17 : « J’ai", "Eccl 8:17"),
            ("en la première aux Corinthiens, chap. VIII , vers. 2 : «", "1Cor 8:2"),
        ],
    )
    def test_his_citations_are_read(self, text: str, locator: str) -> None:
        assert _locators(text, author="Descartes") == [locator]

    def test_the_second_epistle_is_not_the_first(self) -> None:
        # Constructed: only the first epistle is cited this way so far.
        text = "la seconde aux Corinthiens, chap. V, vers. 14"
        assert _locators(text, author="Descartes") == ["2Cor 5:14"]
