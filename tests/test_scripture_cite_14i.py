"""Batch 14i: scripture-cite rules.

* #807 — a Roman chapter token that is not a well-formed numeral (`il`,
  `vill`, `xxxviil`) parsed to a confident wrong chapter. 14i refused
  them; #1007 (batch 14i-bis) now repairs the `l`-for-`i` shape.
* #808 — Pascal cites in Roman chapters and in the Vulgate's four books
  of Kings; his only rule read Arabic chapters, so it emitted nothing.
* #811 — Renan and Spinoza number the Psalms as the Hebrew Bible does,
  and Sacy and the Vulgate do not. Psalms 10–147 are refused for them
  until a versification map exists (the stopgap; #811 stays open).
* #809 / #576 — Spinoza's own `<Book> cap. N v. M` convention.

Every case below is a passage from the live corpus, trimmed.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import ChunkInfo, apply_rules_to_chunk
from minerva.refs.rules.scripture_cite import ScriptureCiteRuleFrRoman
from minerva.refs.rules.scripture_cite._base import _parse_cite_num


def _locators(text: str, *, author: str, lang: str) -> list[str]:
    chunk = ChunkInfo(chunk_id="c1", author=author, work="W", lang=lang, section=None, text=text)
    return [
        c.target_locator
        for c in apply_rules_to_chunk(chunk)
        if c.target_author in {"Sacy", "Vulgate"}
    ]


def _spinoza(text: str) -> list[str]:
    return _locators(text, author="Spinoza", lang="lat")


def _pascal(text: str) -> list[str]:
    return _locators(text, author="Pascal", lang="fra")


def _renan(text: str) -> list[str]:
    return _locators(text, author="Renan", lang="fra")


# ════════════════════════════════════════════════════════════════════
# #807 — malformed Roman numerals
# ════════════════════════════════════════════════════════════════════


class TestMalformedRoman:
    @pytest.mark.parametrize(
        "token", ["il", "vill", "xxxviil", "xxl", "cil", "xvviii", "iiii", "IL"]
    )
    def test_a_token_that_is_not_a_numeral_parses_to_nothing(self, token: str) -> None:
        assert _parse_cite_num(token) is None

    @pytest.mark.parametrize(
        ("token", "value"),
        [("viii", 8), ("xxxviii", 38), ("XLII", 42), ("cxix", 119), ("l", 50), ("xiv", 14)],
    )
    def test_a_well_formed_numeral_still_parses(self, token: str, value: int) -> None:
        assert _parse_cite_num(token) == value

    def test_renan_ocr_chapters_no_longer_bind_the_misfolded_chapter(self) -> None:
        # `xxxviil` used to fold to 13 and bind Jer 13:4. #1007 now repairs
        # it to 38 (tests/test_scripture_cite_14i_bis.py); what 14i fixed
        # here is that it never reads as 13.
        rule = ScriptureCiteRuleFrRoman()
        chunk = ChunkInfo(
            chunk_id="c1",
            author="Renan",
            work="W",
            lang="fra",
            section=None,
            text="voir Jér., xxxviil. 4, et la suite",
        )
        assert [c.target_locator for c in rule.scan(chunk)] == ["Jer 38:4"]


# ════════════════════════════════════════════════════════════════════
# #808 — Pascal: Roman chapters, Vulgate Kings
# ════════════════════════════════════════════════════════════════════


class TestPascal:
    @pytest.mark.parametrize(
        ("text", "locators"),
        [
            # 1 Sam 14:15, "factum est quasi miraculum a Deo".
            ("Miracle ne signifie pas toujours miracle. I Rois, xiv, 15, miracle", ["1Sam 14:15"]),
            # Obedience is better than sacrifice: 1 Sam 15:22.
            ("Michée, admirablement vi. I.R. xv, 22 ; Osée, vi, 6.", ["1Sam 15:22", "Hos 6:6"]),
            (
                "Prophéties accomplies. — III. R. xiii, 2. — IV. R. xxiii, 16.",
                ["1Kgs 13:2", "2Kgs 23:16"],
            ),
            ("donc ils pouvaient bien avoir la loi, IV Rois, xvii, 27.", ["2Kgs 17:27"]),
            ("Is., xxviii, 16", ["Isa 28:16"]),
            # Vulgate-numbered Psalm, against a Vulgate-numbered Bible: kept.
            ("Ps. cxvii, 22", ["Ps 117:22"]),
        ],
    )
    def test_pascal_cites_bind(self, text: str, locators: list[str]) -> None:
        assert _pascal(text) == locators

    def test_renan_keeps_the_protestant_kings(self) -> None:
        # Renan writes `I Sam.` for Samuel, and `Rois` means Kings.
        assert _renan("cf. II Rois, xvii, 6, et") == ["2Kgs 17:6"]


# ════════════════════════════════════════════════════════════════════
# #811 stopgap — Hebrew-numbered Psalms against a Vulgate psalter
# ════════════════════════════════════════════════════════════════════


class TestHebrewPsalms:
    @pytest.mark.parametrize(
        "text", ["voir Ps. XLII, 3, et", "voir Ps. cxviii, 6, et", "voir Ps. x, 4, et"]
    )
    def test_renan_psalms_10_to_147_are_refused(self, text: str) -> None:
        assert _renan(text) == []

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("voir Ps. vi, 6, et", "Ps 6:6"),
            ("voir Ps. ix, 3, et", "Ps 9:3"),
            ("voir Ps. cxlviii, 5, et", "Ps 148:5"),
        ],
    )
    def test_renan_psalms_numbered_alike_are_kept(self, text: str, locator: str) -> None:
        assert _renan(text) == [locator]

    def test_spinoza_psalms_10_to_147_are_refused(self) -> None:
        assert _spinoza("ad significandum halitum, ut Psal. 135 v. 17,[heb.] etiam") == []
        assert (
            _spinoza("nisi tandem veram beatitudinem intellexisset (vide Psal. 73). Salomon") == []
        )

    def test_spinoza_psalm_148_is_kept(self) -> None:
        assert _spinoza("ut in Psal. 148 v. 6 et Jerem. cap. 31 v. 35-36. Philosophus") == [
            "Ps 148:6",
            "Jer 31:35",
        ]


# ════════════════════════════════════════════════════════════════════
# #809 / #576 — Spinoza's `cap. N v. M`
# ════════════════════════════════════════════════════════════════════


class TestSpinoza:
    @pytest.mark.parametrize(
        ("text", "locators"),
        [
            ("Nam dicitur Gen. cap. 20 v. 6 Et dixit ipsi", ["Gen 20:6"]),
            ("ut constat ex Exodo cap. 25 v. 22, ubi ait", ["Exod 25:22"]),
            ("vide Numeri cap. 6 v. 23) benedixit", ["Num 6:23"]),
            ("ut Job. cap. 33 v. 4 [heb.] Spiritus Dei me fecit", ["Job 33:4"]),
            ("Philosophus praeterea in suo Eccl. cap. 1 v. 10 clarissime docet", ["Eccl 1:10"]),
            # `v. ultimo`: the chapter is all the rule can bind.
            ("quia 1 Shamuelis cap. 3 v. ultimo dicitur", ["1Sam 3"]),
            (
                "(vide Josuae cap. 6. vers. 26., Judicum cap. 21. vers. 18. et 1. Samuëlis cap. 14. vers. 24.)",
                ["Josh 6:26", "Judg 21:18", "1Sam 14:24"],
            ),
            ("ut Shamuëlis I cap. 30 v. 12 [heb.] et rediit", ["1Sam 30:12"]),
            ("in libr. 2 Samuël. cap. 14 v. 22 scribitur", ["2Sam 14:22"]),
            ("ex primo Paralip. cap. 21, ubi Deus", ["1Chr 21"]),
            ("vide Paral. lib. 2. cap. 26. v. 22.), quem", ["2Chr 26:22"]),
            ("concinnavit (vide Paralip. 1. cap. 28. v. 11. 12. etc.)", ["1Chr 28:11"]),
        ],
    )
    def test_cap_v_cites(self, text: str, locators: list[str]) -> None:
        assert _spinoza(text) == locators

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            # Spinoza reads the Hebrew Bible: `Regum` is Kings, never Samuel.
            # 1 Kgs 7:23 is the molten sea; 1 Kgs 8:27, heaven cannot contain thee.
            ("textum illum lib. 1 Reg. cap. 7 v. 23 non intelligere", "1Kgs 7:23"),
            ("comprehendi (vide I. Reg. cap. 8. v. 27.), quandoquidem", "1Kgs 8:27"),
            ("Michaeas (vide Regum Lib. 1 cap. 22 v. 23) de Prophetis", "1Kgs 22:23"),
            ("ignorabant (vide lib. 2 Regum cap. 17 v. 25-26 etc.).", "2Kgs 17:25"),
            ("Numeri cap. 11 v. 17 et Primi Regum cap. 22 v. 2 etc.", "1Kgs 22:2"),
        ],
    )
    def test_kings_are_hebrew_numbered(self, text: str, locator: str) -> None:
        assert locator in _spinoza(text)

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            # Chapter before the book. The generic Roman rule read `v.` as
            # chapter 5 and bound Gen 5:18 (#576's registration).
            ("Cap. 14 Gen. v. 18-20 narratur, quod Malkitsedek", "Gen 14:18"),
            ("Denique ex cap. 4 Gen. v. 7 clarissime constat", "Gen 4:7"),
            ("ex Chao (vide cap. 1 Gen. v. 2) in ordinem", "Gen 1:2"),
        ],
    )
    def test_chapter_first(self, text: str, locator: str) -> None:
        assert _spinoza(text) == [locator]

    @pytest.mark.parametrize(
        ("text", "locators"),
        [
            # Verse first, then chapter, then book and its ordinal.
            ("legit et etiam v. 2 cap. 6 Samuël. 2, nempe et surrexit", ["2Sam 6:2"]),
            ("quod v. 37 cap. 13 Sam. 2 perturbatus et truncatus sit", ["2Sam 13:37"]),
            ("cum v. 18 cap. 32 Jerem. etc. Shamuël credebat", ["Jer 32:18"]),
            ("skiae ex v. 17 cap. 18 lib. 2 Regum, ex relatione Esaiae", ["2Kgs 18:17"]),
            ("in epistola ad Corinthios 1, cap. 14 v. 6 Paulus duo", ["1Cor 14:6"]),
            # "Samuël. 2" is the second book of Samuel, not its chapter 2.
            # Its chapter-first, verse-less cite is read since #1009: the
            # two parallel accounts of Nathan's oracle.
            (
                "Praeterea cap. 7 Samuël. 2 in libr. 1 Paralip. cap. 17 descriptum",
                ["2Sam 7", "1Chr 17"],
            ),
        ],
    )
    def test_ordinal_after_the_book(self, text: str, locators: list[str]) -> None:
        assert _spinoza(text) == locators

    @pytest.mark.parametrize(
        "text",
        [
            # A numbered book with no ordinal and no `cap.`: the number is
            # the book's, so there is no chapter to bind.
            "Sic etiam capita 17, 18 etc. Samuëlis 1 ex alio historico desumpta sunt",
            # `v.` is versus, not a Roman chapter, and there is no chapter here.
            "Item in eodem Psal. v. 9 [heb.] benignus est Deus",
            # Sentence words and a non-biblical source.
            "Nam cap. 3 hujus tractatus ostendimus",
            "Deinde cap. 5 diximus",
            "ut Curtius lib. 4 cap. 10 narrat",
            # An ordinal before a book the lexicon does not know (Josephus).
            "ut Josephus lib. 4 Antiq. cap. 8 narrat",
        ],
    )
    def test_non_cites_are_left_alone(self, text: str) -> None:
        assert _spinoza(text) == []

    def test_secundo_reads_as_the_second_book(self) -> None:
        assert _spinoza("ut patet ex secundo Regum cap. 2 v. 3 et") == ["2Kgs 2:3"]

    def test_a_book_is_read_once_when_two_shapes_claim_it(self) -> None:
        # Verse-first claims "Exodi"; the book-first reading of the same
        # word that follows is dropped rather than emitted twice.
        assert _spinoza("vide v. 7 cap. 34 Exodi cap. 2 et alibi") == ["Exod 34:7"]

    def test_only_latin_chunks(self) -> None:
        from minerva.refs.rules.scripture_cite import ScriptureCiteRuleSpinoza

        chunk = ChunkInfo(
            chunk_id="c1",
            author="Spinoza",
            work="W",
            lang="nld",
            section=None,
            text="Gen. cap. 20 v. 6",
        )
        assert list(ScriptureCiteRuleSpinoza().scan(chunk)) == []


class TestSpinozaDetachedOrdinal:
    """#1019: the epistle's number can stand before `Epist.` or `ad`."""

    @pytest.mark.parametrize(
        ("text", "locators"),
        [
            # 2 Cor 3:3: "non atramento, sed Spiritu Dei vivi".
            (
                "secundum illud Apostoli in 2. Epist. ad Corinth. cap. 3. v. 3. Dei Epistolam",
                ["2Cor 3:3"],
            ),
            # 2 Pet 2:15-16 is Balaam, which is why Jude 11 follows.
            (
                "de eo vide 2 Epist. Petr. cap. 2 v. 15-16 et Judae v. 11), nemo",
                ["2Pet 2:15"],
            ),
            ("sed contra in 1 ad Corinth. cap. 7 v. 40 Paulus", ["1Cor 7:40"]),
        ],
    )
    def test_detached_ordinal_picks_the_epistle(self, text: str, locators: list[str]) -> None:
        assert _spinoza(text) == locators

    def test_the_ordinal_is_carried_at_full_confidence(self) -> None:
        chunk = ChunkInfo(
            chunk_id="t",
            author="Spinoza",
            work="w",
            lang="lat",
            section=None,
            text="in 2. Epist. ad Corinth. cap. 3. v. 3. Dei",
        )
        (cand,) = apply_rules_to_chunk(chunk)
        assert cand.confidence == pytest.approx(0.90)
        assert cand.source_form_snapshot.startswith("2. Epist. ad Corinth")

    def test_a_chapter_number_is_not_taken_for_the_epistle(self) -> None:
        # "cap. 2" is not an ordinal slot: the bridge must not let the
        # chapter of one cite become the epistle number of the next.
        assert _spinoza("Petr. cap. 2 ad Corinth. cap. 7 v. 40") == ["1Pet 2", "1Cor 7:40"]
