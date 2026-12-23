"""#1061 — Renan's scans break a verse's second digit into a mark.

`Jean, vi, 1! et suiv.` was read as verse 1. The digit cannot be read back
(`1!` is 11 in one place and 19 in another), so the cite keeps its chapter
only, as #1049 does for `x, 4o`. Every passage is from the live corpus.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import ChunkInfo, apply_rules_to_chunk


def _locators(text: str, author: str = "Renan", lang: str = "fra") -> list[str | None]:
    chunk = ChunkInfo(chunk_id="c1", author=author, work="W", lang=lang, section=None, text=text)
    return [c.target_locator for c in apply_rules_to_chunk(chunk) if c.target_locator]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        ("et suiv.; Jean, vi, 1! et suiv.", "John 6"),
        ("2. I Sam., xxvi, 1!); Ruth", "1Sam 26"),
        ("2. II Rois, ix, 1 ! ; Jér.", "2Kgs 9"),
        ('que Lud (Gen., x,2"2) est rattaché', "Gen 10"),
        ('VI, 64: Marc. xiv. 6"2; ', "Mark 14"),
        ("23-4; Jean, iv, 4'k plicatioii", "John 4"),
        ("suiv.; Luc, XXII, 3'J et suiv.", "Luke 22"),
        ("xin, 22; Luc, xii, 1 i et suiv.", "Luke 12"),
    ],
)
def test_a_broken_verse_keeps_only_its_chapter(text: str, locator: str) -> None:
    assert _locators(text) == [locator]


@pytest.mark.parametrize(
    ("text", "locator"),
    [
        # The damage is to the end of the range; the verse is whole.
        ("6. Matth., XVII, 18-1!); ", "Matt 17:18"),
        ("1. Luc, XVIII, 9-1 i; comp. ibid", "Luke 18:9"),
        # A closing quotation mark, an apostrophe, a pronoun.
        ('dit: "Jean, vi, 1" et', "John 6:1"),
        ("« Jean, vi, 1 il dit", "John 6:1"),
        ("3. Jér., XII, 7-17*", "Jer 12:7"),
    ],
)
def test_a_whole_verse_is_kept(text: str, locator: str) -> None:
    assert _locators(text) == [locator]


def test_an_exclamation_mark_ends_a_german_sentence() -> None:
    assert "Matt 5:3" in _locators("So steht es Matth. 5, 3!", author="Nietzsche", lang="deu")
