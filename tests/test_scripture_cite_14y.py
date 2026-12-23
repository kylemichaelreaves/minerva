"""Batch 14y: a verse number OCR broke is not read as a shorter one (#1049).

"Lévit., XXV, 4G" is 25:46 and "Matth. xvi. 1 3" is 16:13. The verse group
stopped at the damage, and 25:4 and 16:1 exist, so the canon let them pass.

Every case below is a passage from the live corpus, trimmed, unless it says
otherwise.
"""

from __future__ import annotations

import pytest

from minerva.refs.rules import Candidate, ChunkInfo, apply_rules_to_chunk

BIBLES = {"Sacy", "Vulgate", "Luther Bibel 1912", "King James Bible"}


def _cite(text: str, *, author: str = "Renan", lang: str = "fra") -> Candidate:
    chunk = ChunkInfo(chunk_id="c1", author=author, work="W", lang=lang, section=None, text=text)
    (cite,) = [c for c in apply_rules_to_chunk(chunk) if c.target_author in BIBLES]
    return cite


class TestLetterInTheVerse:
    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("4. Lévit., XXV, 4G.", "Lev 25"),
            ("Marc, x, 4o.", "Mark 10"),
            ("I Rois, ix, 1A-13, récit en", "1Kgs 9"),
            ("Luc, VI, 2î-2o.", "Luke 6"),
            ("Luc, ix, 2fi: xii. 8-9.", "Luke 9"),
        ],
    )
    def test_the_chapter_is_kept_and_the_verse_dropped(self, text: str, locator: str) -> None:
        cite = _cite(text)
        assert (cite.target_locator, cite.source_method) == (locator, "rule_weak")

    def test_latin_too(self) -> None:
        cite = _cite("Prov. xv. 1l: Sermo durus", author="Hobbes", lang="lat")
        assert (cite.target_locator, cite.source_method) == ("Prov 15", "rule_weak")

    @pytest.mark.parametrize(
        ("text", "locator"),
        [
            ("1 Rois, xv, 9et suiv. ; II", "1Kgs 15:9"),
            ("Luc, xxii, 26etsuiv.", "Luke 22:26"),
            # Only the end of the range is damaged.
            ("Ézéch., xxviii, 20-2G.", "Ezek 28:20"),
        ],
    )
    def test_a_whole_verse_stays_strong(self, text: str, locator: str) -> None:
        cite = _cite(text)
        assert (cite.target_locator, cite.source_method) == (locator, "rule_strong")

    @pytest.mark.parametrize("suffix", ["f", "ff", "a", "b"])
    def test_a_real_suffix_is_not_damage(self, suffix: str) -> None:
        # Constructed: the German convention for "and following" and half-verses.
        cite = _cite(f"Matth. 5, 16{suffix}.", author="Kant", lang="deu")
        assert (cite.target_locator, cite.source_method) == ("Matt 5:16", "rule_strong")


class TestSpacedDigit:
    @pytest.mark.parametrize(
        ("text", "author", "lang", "locator"),
        [
            ("Matth. xvi. 1 3) : Quemnam", "Hobbes", "lat", "Matt 16:13"),
            ("Exod. xxxiii. 1 1), Dominus", "Hobbes", "lat", "Exod 33:11"),
            ("Matth., VIII, 1 2 ; xxii", "Renan", "fra", "Matt 8:12"),
            ("4. Hebr., ix, 1 1 et suiv.", "Renan", "fra", "Heb 9:11"),
        ],
    )
    def test_the_two_halves_are_joined(
        self, text: str, author: str, lang: str, locator: str
    ) -> None:
        cite = _cite(text, author=author, lang=lang)
        assert (cite.target_locator, cite.source_method) == (locator, "rule_weak")

    def test_the_span_covers_both_halves(self) -> None:
        text = "4. Hebr., ix, 1 1 et suiv."
        cite = _cite(text)
        assert text[cite.source_span_start : cite.source_span_end] == "Hebr., ix, 1 1"
        assert cite.source_form_snapshot == "Hebr., ix, 1 1"

    def test_a_verse_the_chapter_lacks_is_not_made(self) -> None:
        # Acts 1 has 26 verses, so this is not 1:44.
        assert _cite("Act., I, 4 4.").target_locator == "Acts 1:4"

    def test_the_next_book_keeps_its_ordinal(self) -> None:
        # Constructed.
        text = "Luc, i, 1 2 Sam., vii, 5"
        chunk = ChunkInfo("c1", "Renan", "W", "fra", None, text)
        locators = [c.target_locator for c in apply_rules_to_chunk(chunk)]
        assert locators == ["Luke 1:1", "2Sam 7:5"]


def test_the_king_james_too() -> None:
    cite = _cite("and Matt. 16: 1 8, which states", author="Hegel", lang="eng")
    assert (cite.target_locator, cite.source_method) == ("Matt 16:18", "rule_weak")
