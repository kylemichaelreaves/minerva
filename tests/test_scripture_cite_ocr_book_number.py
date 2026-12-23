"""#1057 — Renan's scans print the `II` of a numbered book as `11`, `Il`,
`il`, `Ii`, `H` or `U`, and its `I` as `l`.

`Chron.` has a bare default, so those cites were bound to 1 Chronicles.
The other books have none, so theirs were not read at all. Every passage
below is from the live corpus, trimmed.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import Candidate, ChunkInfo, apply_rules_to_chunk


def _cites(text: str) -> list[Candidate]:
    chunk = ChunkInfo(chunk_id="c1", author="Renan", work="W", lang="fra", section=None, text=text)
    return [c for c in apply_rules_to_chunk(chunk) if c.target_author == "Sacy"]


@pytest.mark.parametrize(
    ("text", "locator", "form"),
    [
        ("i. 11 Chron., xvi, 7-10.", "2Chr 16:7", "11 Chron., xvi, 7-10"),
        ("les mêmes (Il Chron., XII, 3).", "2Chr 12:3", "Il Chron., XII, 3"),
        ("3. H Chron., VI, 13; Esdras", "2Chr 6:13", "H Chron., VI, 13"),
        ("3 U Chron., xxiv, 18", "2Chr 24:18", "U Chron., xxiv, 18"),
        ("Cf. 11 Rois, xxv, 19.", "2Kgs 25:19", "11 Rois, xxv, 19"),
        ("Ii Rois, xviii, 8.", "2Kgs 18:8", "Ii Rois, xviii, 8"),
        ("28; Il Sam., xiv, 9", "2Sam 14:9", "Il Sam., xiv, 9"),
        ("Comp. Il Cor., v, 17.", "2Cor 5:17", "Il Cor., v, 17"),
        ("3. Il Tim., IV, 10.", "2Tim 4:10", "Il Tim., IV, 10"),
        ("1. l Macch., 1, 15.", "1Macc 1:15", "l Macch., 1, 15"),
        ("cependant l Tim., II, 9", "1Tim 2:9", "l Tim., II, 9"),
    ],
)
def test_a_misread_numeral_names_its_book(text: str, locator: str, form: str) -> None:
    cites = _cites(text)
    assert [(c.target_locator, c.source_form_snapshot) for c in cites] == [(locator, form)]


def test_a_repaired_numeral_is_left_for_the_judge() -> None:
    """A guess about a glyph is not a definitional cite, so llm-verify,
    which skips `rule_strong`, has to see it."""

    assert [c.source_method for c in _cites("Cf. 11 Rois, xxv, 19.")] == ["rule_weak"]
    assert [c.source_method for c in _cites("Cf. II Rois, xxv, 19.")] == ["rule_strong"]


@pytest.mark.parametrize(
    ("text", "locators"),
    [
        # A footnote number carries a period; a book's does not.
        ("11. Chron., xvi, 7.", ["1Chr 16:7"]),
        # `il` is a pronoun and `Jean` a man, so no numeral is read there.
        ("— il Jean, iii, 5", ["John 3:5"]),
        ("H Matth., v, 3", ["Matt 5:3"]),
    ],
)
def test_what_is_not_a_misread_numeral(text: str, locators: list[str]) -> None:
    assert [c.target_locator for c in _cites(text)] == locators
