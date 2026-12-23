"""Renan's Hebrew verse numbers outside the Psalms (#1050).

He cites most of the Old Testament as the Hebrew Bible numbers it, and
Sacy follows the Vulgate, which divides some chapters elsewhere. A cite in
one of those chapters bound a neighbouring verse. Seven times he uses
Sacy's numbers after all, and those must stay where they are.

Every cite below is from the live corpus, trimmed.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import ChunkInfo, apply_rules_to_chunk
from minerva.refs.rules.scripture_cite.hebrew_verses import to_sacy, to_vulgate
from minerva.refs.rules.scripture_cite.verse_canon import load_canon


def _sacy(text: str, *, author: str = "Renan") -> list[str | None]:
    chunk = ChunkInfo(chunk_id="c1", author=author, work="W", lang="fra", section=None, text=text)
    return [c.target_locator for c in apply_rules_to_chunk(chunk) if c.target_author == "Sacy"]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        # "The sun shall be turned into darkness."
        ("Joël, iii. 4 ;", "Joel 2:31"),
        # Nimrod.
        ("(Michée, v, 5).", "Mic 5:6"),
        # Solomon's stables.
        ("1. I Rois, v, 6; x, 26.", "1Kgs 4:26"),
        # The three hundred thousand men of Judah.
        ("dans II Chron., xiv, 7.", "2Chr 14:8"),
        # Lending to the poor.
        ("(Exode, xxii, 24)", "Exod 22:25"),
        # "Impious prince of Israel".
        ("3. Ézéch., XXI, 30.", "Ezek 21:25"),
        # The eunuch.
        ("l.Deut., xxiii, 2.", "Deut 23:1"),
    ],
)
def test_a_hebrew_number_binds_the_verse_sacy_has_it_at(text: str, locator: str) -> None:
    assert _sacy(text)[0] == locator


@pytest.mark.parametrize(
    ("text", "locator"),
    [("Joël, IV, 13", "Joel 3:13"), ("I Rois, v, 29", "1Kgs 5:15")],
)
def test_a_verse_only_the_hebrew_has_is_no_longer_refused(text: str, locator: str) -> None:
    assert _sacy(text) == [locator]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        # The Via Maris: Hebrew 8:23.
        ("Via maris. Cf. Isaïe, ix, 1 ;", "Isa 9:1"),
        # The curse on Sanballat: Hebrew 3:33-37.
        ("1. Néh., IV, 1-5; vi, 14.", "Neh 4:1"),
        # The shewbread: Hebrew 10:34.
        ("Néh., x, 33", "Neh 10:33"),
        # Jacob wrestles: Hebrew 32:25.
        ("sur Gen., XXXII, 24;", "Gen 32:24"),
        # "Sing, daughter of Zion": Hebrew 2:14.
        ("Vierge fille de Sion. Cf. Zach., ii, 10.", "Zech 2:10"),
        # The people's oath: Hebrew 10:29.
        ("2. Néh., ch. X, 28-30;", "Neh 10:28"),
        # Heman the singer: Hebrew 6:18.
        ("2. I Chron., VI, 33 et suiv.;", "1Chr 6:33"),
    ],
)
def test_the_cites_he_numbers_as_sacy_does_are_left_alone(text: str, locator: str) -> None:
    assert _sacy(text)[0] == locator


def test_a_verse_both_number_alike_is_unchanged() -> None:
    assert _sacy("1. Isaïe, vi, 4;") == ["Isa 6:4"]


def test_the_new_testament_is_unchanged() -> None:
    assert _sacy("Luc, xxiii, 34") == ["Luke 23:34"]


def test_an_author_who_numbers_as_the_vulgate_does_is_unchanged() -> None:
    assert _sacy("Joël, 3, 4", author="Pascal") == ["Joel 3:4"]


# ── The map itself ───────────────────────────────────────────────────

# Hebrew chapters, by their length in the Hebrew Bible.
_BOUNDARIES = [
    ("Gen", 32, 33, (32, 32)),
    ("Exod", 7, 29, (8, 4)),
    ("Lev", 5, 26, (6, 7)),
    ("Num", 17, 28, (17, 13)),
    ("1Chr", 5, 41, (6, 15)),
    ("Neh", 3, 38, (4, 6)),
    ("Job", 41, 26, (41, 25)),
    ("Dan", 3, 33, (3, 100)),
    ("Joel", 4, 21, (3, 21)),
    ("Mal", 3, 24, (4, 6)),
    ("Zech", 2, 17, (2, 13)),
]


@pytest.mark.parametrize(("book", "chap", "last", "expected"), _BOUNDARIES)
def test_a_chapters_last_hebrew_verse_lands_on_sacys(
    book: str, chap: int, last: int, expected: tuple[int, int]
) -> None:
    assert to_sacy(book, chap, last) == expected


@pytest.mark.parametrize(
    ("book", "chap", "verse", "expected"),
    [
        # "One law for you and the stranger": Sacy joins Hebrew 15 and 16.
        ("Num", 15, 15, (15, 15)),
        ("Num", 15, 16, (15, 15)),
        ("Num", 15, 18, (15, 17)),
        # The mourning for Aaron.
        ("Num", 20, 29, (20, 30)),
        # "Moses brought their cause before the Lord."
        ("Num", 27, 5, (27, 4)),
        # Malchiah the goldsmith's son.
        ("Neh", 3, 31, (3, 30)),
        # "I would strengthen you with my mouth."
        ("Job", 16, 5, (16, 6)),
        ("Job", 16, 4, (16, 4)),
    ],
)
def test_a_verse_moved_by_one_inside_a_chapter(
    book: str, chap: int, verse: int, expected: tuple[int, int]
) -> None:
    assert to_sacy(book, chap, verse) == expected


def test_every_mapped_verse_exists_in_the_vulgate() -> None:
    from minerva.refs.rules.scripture_cite.hebrew_verses import RANGES

    vulgate = load_canon()["Vulgate"]
    for book, ranges in RANGES.items():
        for chap, first, last, _, _ in ranges:
            for verse in range(first, last + 1):
                c, v = to_vulgate(book, chap, verse)
                assert 1 <= v <= vulgate[book][c - 1], (book, chap, verse)


# ── Spinoza, into the Vulgate (#1067) ────────────────────────────────


def _vulgate(text: str) -> list[str | None]:
    chunk = ChunkInfo(
        chunk_id="c1", author="Spinoza", work="W", lang="lat", section=None, text=text
    )
    return [c.target_locator for c in apply_rules_to_chunk(chunk) if c.target_author == "Vulgate"]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        # God would not hear Balaam.
        ("converterit (vide Deut. cap. 23 v. 6, Jos. 24 v. 10)", "Deut 23:5"),
        # Nebuchadnezzar reads the entrails.
        ("(vide Ezechiëlis cap. 21 v. 26) in extis", "Ezek 21:21"),
        # No one is so just that he never sins.
        ("nunquam peccet (vide Eccl. cap. 7 v. 20).", "Eccl 7:21"),
        # "My spirit remains among you."
        ("ait Hagaeus cap. 2 v. 5", "Hag 2:6"),
    ],
)
def test_spinozas_hebrew_number_binds_the_vulgates_verse(text: str, locator: str) -> None:
    assert _vulgate(text)[0] == locator


def test_spinozas_one_vulgate_number_is_left_alone() -> None:
    # "Nor conceal him": Hebrew 13:9.
    assert _vulgate("(vide Levit. cap. 5. v. 1. et Deut. cap. 13. v. 8. 9.)")[-1] == "Deut 13:8"


def test_the_vulgate_does_not_split_isaiah_45_23_as_sacy_does() -> None:
    assert to_vulgate("Isa", 45, 25) == (45, 25)
    assert to_sacy("Isa", 45, 25) == (45, 26)
    assert to_vulgate("Joel", 4, 13) == (3, 13)
