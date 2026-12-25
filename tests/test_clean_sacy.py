"""Tests for the Sacy OCR repair (#557).

Ten verses of the French Sacy OSIS file carry the same capital-I
misread, in two shapes that need two different detectors — which is the
part worth keeping, because a second edition with this OCR profile
would need both tests and not the one that happened to fire.

Shape A (1 verse) — the verse number ate the word. `Il` was read as
`11` and appended to the verse number, so `Lam.3.7` became `Lam.3.711`
and its text lost its subject. Lamentations 3:7 is simply absent from
the edition as a result. Caught by a verse-number range check.

Shape B (9 verses) — the number is fine and the text kept the damage:
`Il`/`Ils` read as `ll`/`lls`, lowercase L. Invisible to the range
check. Caught by a literal match, which is unambiguous because French
has no word `ll` or `lls`.

Two detectors that look plausible and are not, recorded on the issue so
nobody re-walks them: osisIDs ending in three-or-more digits are almost
all Psalm 118, which genuinely has 176 verses here; and "verse number
ends in 11 and the text starts lowercase" returns 48 hits of which 47
are ordinary Sacy continuations.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "clean_sacy_fra", REPO / "scripts" / "clean-sacy-fra.py"
)
assert _spec is not None
assert _spec.loader is not None
cs = importlib.util.module_from_spec(_spec)
sys.modules["clean_sacy_fra"] = cs
_spec.loader.exec_module(cs)


class TestShapeA:
    """The verse number absorbed the verse's own first word."""

    def test_lam_3_711_is_repaired_in_both_fields(self) -> None:
        line = (
            "<verse osisID='Lam.3.711'>a élevé des forts contre moi pour "
            "m'empêcher de sortir ; il a appesanti mes fers.</verse>"
        )
        out, n = cs.repair_text(line)
        assert n == 1
        # Both halves of the same event have to be undone: the id and
        # the missing subject.
        assert "osisID='Lam.3.7'" in out
        assert ">Il a élevé des forts" in out
        assert "711" not in out

    def test_a_legitimate_high_verse_number_is_left_alone(self) -> None:
        """Psalm 118 really does have 176 verses in this versification.
        A rule keyed on "long verse number" rather than "out of range"
        would rewrite scripture."""

        line = "<verse osisID='Ps.118.176'>Je me suis égaré comme une brebis</verse>"
        out, n = cs.repair_text(line)
        assert n == 0
        assert out == line

    @pytest.mark.parametrize("verse", ["Matt.2.11", "Luke.3.11", "John.15.11"])
    def test_verse_numbers_ending_in_11_are_not_suspects(self, verse: str) -> None:
        """The signature the issue first proposed — number ends in `11`,
        text starts lowercase — returns 48 hits of which 47 are ordinary
        continuations that begin lowercase by style."""

        line = f"<verse osisID='{verse}'>et il leur dit encore ceci</verse>"
        out, n = cs.repair_text(line)
        assert n == 0
        assert out == line


class TestShapeB:
    """The number is fine; the text kept the damage."""

    @pytest.mark.parametrize(
        "damaged,fixed",
        [
            ("ll lui a mis dans l'esprit", "Il lui a mis dans l'esprit"),
            ("ll fit le mal devant le Seigneur", "Il fit le mal devant le Seigneur"),
            ("lls demeurèrent avec lui", "Ils demeurèrent avec lui"),
            ("lls ont erré dans la solitude", "Ils ont erré dans la solitude"),
        ],
    )
    def test_leading_ll_becomes_il(self, damaged: str, fixed: str) -> None:
        line = f"<verse osisID='Exod.35.34'>{damaged}</verse>"
        out, n = cs.repair_text(line)
        assert n == 1
        assert f">{fixed}<" in out

    def test_only_the_verse_opening_is_touched(self) -> None:
        """Anchored to the start of the verse text. `ll` mid-verse would
        be part of a real word — and rewriting it would corrupt one."""

        line = "<verse osisID='Gen.1.1'>Au commencement Dieu créa</verse>"
        out, n = cs.repair_text(line)
        assert n == 0
        assert out == line

    def test_a_real_word_starting_with_ll_is_not_a_target(self) -> None:
        """The rule requires `ll` or `lls` as a whole word. French has
        no such word, which is what makes the match safe — but a word
        merely *beginning* `ll` must still survive."""

        line = "<verse osisID='Gen.1.2'>llanos étaient vides</verse>"
        out, n = cs.repair_text(line)
        assert n == 0
        assert out == line


class TestIdempotence:
    def test_second_pass_changes_nothing(self) -> None:
        line = (
            "<verse osisID='Lam.3.711'>a élevé des forts</verse>\n"
            "<verse osisID='Exod.40.22'>ll mit aussi le chandelier</verse>"
        )
        once, n1 = cs.repair_text(line)
        twice, n2 = cs.repair_text(once)
        assert n1 == 2
        assert n2 == 0
        assert once == twice


class TestPopulation:
    """The whole point of the sweep on the issue: it is ten verses, not
    one, and not systematic."""

    def test_the_full_ten_verse_population_is_repaired_together(self) -> None:
        shape_b = [
            ("Exod.35.34", "ll lui a mis dans l'esprit"),
            ("Exod.40.22", "ll mit aussi le chandelier"),
            ("Exod.40.28", "ll posa aussi le bassin"),
            ("2Kgs.24.19", "ll fit le mal devant le Seigneur"),
            ("2Chr.25.2", "ll fit le bien en la présence"),
            ("Job.2.13", "lls demeurèrent avec lui"),
            ("Ps.83.13", "ll ne privera point de ses biens"),
            ("Ps.106.4", "lls ont erré dans la solitude"),
            ("John.15.2", "ll retranchera toutes les branches"),
        ]
        doc = "\n".join(
            ["<verse osisID='Lam.3.711'>a élevé des forts</verse>"]
            + [f"<verse osisID='{vid}'>{text}</verse>" for vid, text in shape_b]
        )
        out, n = cs.repair_text(doc)
        assert n == 10
        assert "Lam.3.711" not in out
        assert ">ll " not in out
        assert ">lls " not in out


def _chapter(ref: str, *body: str) -> str:
    """One chapter as the file writes it, a verse or title to a line."""

    lines = "\n".join(f"        {line}" for line in body)
    return f"      <chapter osisID='{ref}'>\n{lines}\n      </chapter>\n"


def _verses(ref: str, *numbers: int) -> list[str]:
    """Verses numbered as given, each with the text of its true position."""

    return [
        f"<verse osisID='{ref}.{n}'>text {i}.</verse>" for i, n in enumerate(numbers, numbers[0])
    ]


def _ids(text: str) -> list[str]:
    return re.findall(r"<verse osisID='([^']+)'", text)


class TestEzekiel:
    """The file merges Ezekiel 6 and 7, so every later chapter's id is one
    low while its printed heading is right (#1027)."""

    MERGED = (
        _chapter(
            "Ezek.6",
            "<title>CHAPITRE VI</title>",
            "<verse osisID='Ezek.6.1'>Le Seigneur m'adressa encore sa parole et me dit :</verse>",
            "<verse osisID='Ezek.6.2'>Fils de l'homme, tournez le visage</verse>",
            "<title>CHAPITRE VII</title>",
            "<title>La ruine de la terre d'Israël est proche.</title>",
            "<title>l Le Seigneur m'adressa encore sa parole et me dit :</title>",
            "<verse osisID='Ezek.6.2'>Et vous, fils de l'homme</verse>",
            "<verse osisID='Ezek.6.3'>Votre fin est arrivée</verse>",
        )
        + _chapter(
            "Ezek.7",
            "<title>CHAPITRE VIII</title>",
            "<verse osisID='Ezek.7.1'>Le cinquième jour du sixième mois</verse>",
        )
        + _chapter(
            "Ezek.47",
            "<title>CHAPITRE XLVIII</title>",
            "<verse osisID='Ezek.47.1'>Et voici les noms des tribus</verse>",
        )
    )

    def test_each_chapter_takes_the_number_it_is_headed_with(self) -> None:
        out, _ = cs.repair_text(self.MERGED)
        assert _ids(out) == [
            "Ezek.6.1",
            "Ezek.6.2",
            "Ezek.7.1",
            "Ezek.7.2",
            "Ezek.7.3",
            "Ezek.8.1",
            "Ezek.48.1",
        ]
        assert re.findall(r"<chapter osisID='([^']+)'", out) == [
            "Ezek.6",
            "Ezek.7",
            "Ezek.8",
            "Ezek.48",
        ]
        assert out.count("<chapter ") == out.count("</chapter>")

    def test_the_verse_filed_as_a_heading_is_restored(self) -> None:
        out, _ = cs.repair_text(self.MERGED)
        assert (
            "<verse osisID='Ezek.7.1'>Le Seigneur m'adressa encore sa parole "
            "et me dit :</verse>" in out
        )
        assert "<title>l Le Seigneur" not in out

    def test_a_second_pass_does_not_shift_it_again(self) -> None:
        once, _ = cs.repair_text(self.MERGED)
        assert cs.repair_text(once) == (once, 0)

    def test_other_books_keep_their_chapters(self) -> None:
        doc = _chapter("Dan.7", "<title>CHAPITRE VII</title>", *_verses("Dan.7", 1, 2))
        assert cs.repair_text(self.MERGED + doc)[0].endswith(doc)


class TestSequence:
    """A verse number OCR misread, which its neighbours give back."""

    @pytest.mark.parametrize(
        ("printed", "true"),
        [
            ((22, 23, 21, 25), [22, 23, 24, 25]),  # 1 Sam 14:24
            ((14, 15, 18, 17, 18), [14, 15, 16, 17, 18]),  # 1 Kgs 10:16
            ((34, 35, 30), [34, 35, 36]),  # 2 Kgs 10:36, the last verse
            ((28, 20, 30, 31), [28, 29, 30, 31]),  # Jer 49:29
        ],
    )
    def test_a_number_out_of_sequence_is_read_from_its_neighbours(
        self, printed: tuple[int, ...], true: list[int]
    ) -> None:
        out, n = cs.repair_text(_chapter("1Sam.14", *_verses("1Sam.14", *printed)))
        assert _ids(out) == [f"1Sam.14.{v}" for v in true]
        assert n == 1

    def test_a_missing_verse_is_not_filled_in(self) -> None:
        """2 Cor 7 lacks verse 14 here; 15 is still 15."""

        doc = _chapter("2Cor.7", *_verses("2Cor.7", 12, 13, 15))
        assert cs.repair_text(doc) == (doc, 0)

    def test_two_misread_in_a_row_are_named_one_by_one(self) -> None:
        doc = _chapter(
            "Deut.1",
            "<verse osisID='Deut.1.44'>Alors les Amorrhéens sortirent</verse>",
            "<verse osisID='Deut.1.15'>Au retour, vous avez pleuré</verse>",
            "<verse osisID='Deut.1.16'>Ainsi vous avez séjourné longtemps</verse>",
        )
        assert _ids(cs.repair_text(doc)[0]) == ["Deut.1.44", "Deut.1.45", "Deut.1.46"]

    def test_nehemiah_2_90_is_verse_20(self) -> None:
        doc = _chapter(
            "Neh.2",
            "<verse osisID='Neh.2.19'>Mais Sanaballat</verse>",
            "<verse osisID='Neh.2.90'>Et je leur répondis, et leur dis</verse>",
        )
        assert _ids(cs.repair_text(doc)[0]) == ["Neh.2.19", "Neh.2.20"]


class TestRunningHeads:
    def test_a_page_heading_filed_as_verse_2_is_dropped(self) -> None:
        doc = _chapter(
            "2Thess.2",
            "<verse osisID='2Thess.2.2'>que vous ne vous laissiez pas</verse>",
            "<verse osisID='2Thess.2.3'>Que personne ne vous séduise</verse>",
            "<verse osisID='2Thess.2.2'>Thessaloniciens 3</verse>",
        )
        out, n = cs.repair_text(doc)
        assert _ids(out) == ["2Thess.2.2", "2Thess.2.3"]
        assert n == 1


class TestJeremiah46:
    def test_the_verses_misfiled_under_44_go_back(self) -> None:
        """46:6-15 sit at the end of chapter 44, numbered 8, 7, 8 … 15."""

        doc = _chapter(
            "Jer.44",
            "<verse osisID='Jer.44.30'>Voici ce que dit le Seigneur</verse>",
            "<title>JÉRÉMIE</title>",
            "<verse osisID='Jer.44.8'>Que les plus rapides à la course</verse>",
            *[f"<verse osisID='Jer.44.{n}'>text {n}.</verse>" for n in range(7, 16)],
        ) + _chapter(
            "Jer.46",
            "<verse osisID='Jer.46.5'>Mais quoi ! je les vois tout effrayés</verse>",
            "<title>CHAPITRE XLVII     205 </title>",
            "<verse osisID='Jer.46.16'>Ils sont tombés en foule</verse>",
        )
        out, _ = cs.repair_text(doc)
        assert _ids(out) == ["Jer.44.30", *[f"Jer.46.{n}" for n in range(5, 17)]]
        assert "<verse osisID='Jer.46.6'>Que les plus rapides" in out
        assert cs.repair_text(out) == (out, 0)


class TestChapterPattern:
    """What `_CHAPTER_RE` takes as one chapter."""

    def test_an_unclosed_chapter_does_not_swallow_the_next(self) -> None:
        text = "<chapter osisID='Ezek.6'>lost\n  <chapter osisID='Ezek.7'>kept</chapter>\n"
        assert [m.group(1, 2) for m in cs._CHAPTER_RE.finditer(text)] == [("Ezek", "7")]

    def test_many_unclosed_chapters_take_linear_time(self) -> None:
        # About 0.005 s; the quadratic pattern took over 5 s.
        text = "<chapter osisID='Ezek.6'>" * 12_800
        start = time.perf_counter()
        assert cs._CHAPTER_RE.search(text) is None
        assert time.perf_counter() - start < 1
