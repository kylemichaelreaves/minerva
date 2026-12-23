"""Shared scripture-citation rule machinery.

The four language variants (Latin Vulgate, German Luther, English
KJV, French Sacy) all run the identical pipeline — regex over the
chunk text, ``(prefix, abbr)`` lexicon lookup, SBL-locator
construction, ambiguity discount — and differ only in their
parametrization: the lexicon dict, the cite regex, the
ambiguous-bare set, and the target/langs defaults. Each language
module subclasses :class:`BaseScriptureCiteRule` and supplies those
four as plain class attributes (``ClassVar`` — configuration, not
per-instance state).
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import ClassVar

from .. import Candidate, ChunkInfo
from .hebrew_verses import to_sacy, to_vulgate
from .lexicon import (
    _CONF_AMBIGUOUS,
    _CONF_CHAPTER_ONLY,
    _CONF_FULL,
    _sbl_abbr_for,
)
from .verse_canon import exists as _verse_exists
from .verse_canon import load_canon

# Loaded once, at import, into a module global rather than looked up per
# call: `refs.rules.fingerprint` hashes the globals a rule's methods read,
# so a regenerated canon invalidates `refs_scan_state` and the next
# `refs build` re-scans. A lookup through the module object would be
# skipped by that walk (it does not descend into modules), and a canon
# change would sit unseen under every already-scanned chunk — #287's
# failure again. The import of `exists` as a function is for the same
# reason: the walk hashes the logic of the helpers it can reach.
_VERSE_CANON = load_canon()

_ROMAN_VALUES = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
_ROMAN_DIGITS = (
    (100, "c"),
    (90, "xc"),
    (50, "l"),
    (40, "xl"),
    (10, "x"),
    (9, "ix"),
    (5, "v"),
    (4, "iv"),
    (1, "i"),
)


def _to_roman(n: int) -> str:
    """The canonical lowercase spelling of ``n`` (1–399)."""

    out = []
    for value, digits in _ROMAN_DIGITS:
        count, n = divmod(n, value)
        out.append(digits * count)
    return "".join(out)


def _parse_cite_num(raw: str) -> int | None:
    """Chapter/verse token → int. Accepts Arabic digits and Roman
    numerals in either case — 19th-c French editions cite chapters in
    lowercase Roman ("Luc, xxiii, 34" = Luke 23:34). Returns None for
    malformed or implausible values (0, or beyond Ps 150) so the
    caller can skip the match instead of emitting garbage.

    A Roman token must also be the canonical spelling of the number it
    folds to. The fold alone turns any run of ``ivxlc`` into *some*
    integer, and OCR misreads ``i`` as ``l``: Renan's ``xxxviil`` (38)
    folded to 13 and ``vil`` (7) to 44 — real chapters, so the verse
    canon (#519) could not catch them, and the cite bound a different
    passage (#807). A token that does not round-trip is refused here;
    :func:`_repair_roman` offers the one repair measured to hold (#1007)."""

    raw = raw.strip()
    if raw.isdigit():
        n = int(raw)
        return n if 1 <= n <= 176 else None  # Ps 119 has 176 verses
    token = raw.lower()
    total = 0
    prev = 0
    for ch in reversed(token):
        val = _ROMAN_VALUES.get(ch)
        if val is None:
            return None
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    if not 1 <= total <= 176:
        return None
    return total if _to_roman(total) == token else None


# OCR reads a numeral's last ``i`` as ``l``: Renan's ``il``, ``vill``,
# ``xxxviil``, Hobbes's ``xxl``. The run of ``l`` must follow an ``i``,
# ``v`` or ``x``, so a standalone ``l`` (50, "Jér., l, 38") is never read.
_L_FOR_I = re.compile(r"([clxvi]*[ivx])(l+)")


def _repair_roman(raw: str) -> int | None:
    """The chapter an OCR-misread Roman token was, or None (#1007).

    Only a token :func:`_parse_cite_num` refuses is repaired, and only the
    ``l``-for-``i`` shape: the trailing ``l`` run becomes ``i`` and the
    result must itself be a canonical numeral. 26 of Renan's 29 refused
    chapters had this shape; ``xvviii`` and ``cil`` do not. The repair is a
    guess about OCR, so the caller emits the cite as ``rule_weak``, where
    llm-verify reads it against the verse."""

    token = raw.strip().lower()
    if _parse_cite_num(token) is not None:
        return None
    m = _L_FOR_I.fullmatch(token)
    if m is None:
        return None
    return _parse_cite_num(m.group(1) + "i" * len(m.group(2)))


def _chapter(raw: str) -> tuple[int | None, bool]:
    """A cite's chapter, and whether it had to be repaired to read it."""

    chap = _parse_cite_num(raw)
    if chap is not None:
        return chap, False
    chap = _repair_roman(raw)
    return chap, chap is not None


# What follows a verse number when OCR broke it (#1049). A letter: "XXV,
# 4G" is 25:46 and "x, 4o" is 10:40. The number then ends early, and the
# shorter verse nearly always exists, so the canon passes it. Not damage: a
# half-verse or "and following" suffix ("16f", "16ff", "3a"), and an "et
# suiv." printed without its space.
_VERSE_RUNS_ON = re.compile(r"(?!et|(?:ff?|[a-c])\b)[^\W\d_]")
# A space: Hobbes's "Matth. xvi. 1 3" is 16:13. A digit before a capitalized
# word is that word's instead: the ordinal of the next book ("1 2 Sam.") or
# a footnote number ("1 2. Cf.").
_VERSE_SPLIT = re.compile(r" (\d)(?![\d\w])(?!\s*\.?\s*[A-ZÉÈÀ])")


# Targets whose psalter follows the Septuagint/Vulgate numbering. Hebrew
# Ps 10 is the second half of their Ps 9, and they run one behind until
# Hebrew 147 splits into their 146–147; Psalms 1–9 and 148–150 carry the
# same numbers in both. The KJV and Luther follow the Hebrew.
_VULGATE_PSALTER = frozenset({"Vulgate", "Sacy"})
_HEBREW_PSALMS_OFFSET = range(10, 148)
# The Bible in the canon that numbers the Psalms as the Hebrew does, with
# the superscription counted as a verse: where a Hebrew-numbered cite is
# checked before it is renumbered.
_HEBREW_NUMBERED = "Luther Bibel 1912"


def _greek_psalm(hebrew: int, verse: int | None) -> int | None:
    """The Greek (Vulgate, Sacy) psalm a Hebrew-numbered Psalms 10–147
    cite names, or None when only a verse could say which (#811).

    Hebrew 10 is the second half of Greek 9, and 114–115 are together
    Greek 113. Hebrew 116 and 147 are each split in two: 116:1–9 is 114
    and 116:10–19 is 115; 147:1–11 is 146 and 147:12–20 is 147. The rest
    run one behind. Only the chapter is mapped. The two traditions divide
    some psalms' bodies differently (Vulgate 2:12–13 is KJV 2:12), so a
    verse map needs a published versification source, not arithmetic."""

    splits = {116: (9, 114, 115), 147: (11, 146, 147)}
    if hebrew in splits:
        last, first_half, second_half = splits[hebrew]
        if verse is None:
            return None
        return first_half if verse <= last else second_half
    if hebrew == 10:
        return 9
    if hebrew in (114, 115):
        return 113
    return hebrew - 1


def _abbr_carried_period(m: re.Match[str]) -> bool:
    """Did the matched abbreviation keep its trailing period?

    None of the four language regexes captures the period as a group —
    it is written ``\\.?`` so that spelled-out genitive forms
    ("Isaiae 54-13") still match — so read it off the subject string
    at the abbreviation's end rather than adding a group to a pattern
    three other rules inherit.
    """

    end = m.end("abbr")
    return m.string[end : end + 1] == "."


@dataclass(frozen=True)
class BaseScriptureCiteRule:
    """Fires on scripture cite-string syntax in chunk text.

    Each match becomes one :class:`Candidate` with ``target_locator``
    set to ``"<SBL-abbr> <chap>:<verse>"``. The runner's
    ``insert_candidate`` then performs an exact-section lookup
    against the target Bible's chunks and binds ``target_chunk_id``
    directly when a verse is matched.

    Subclasses configure the language via class attributes:

    * ``lexicon`` — ``(prefix, abbr) → canonical book`` mapping.
    * ``cite_re`` — compiled cite regex with named groups ``prefix``,
      ``abbr``, ``chap``, ``verse``. The ``verse`` group may be
      optional (Latin, and French "Juges, ch. xi") or required.
    * ``ambiguous_bare`` — bare abbrevs whose default resolution is
      ambiguous (Cor without I/II); emitted at low confidence.
    * ``word_collision`` — abbrevs that are also ordinary words in
      the language; emitted at low confidence only when the cite's
      optional trailing period is absent.

    and instance-field defaults for ``name`` / ``target_author`` /
    ``langs``.
    """

    name: str = ""
    target_author: str = ""
    langs: tuple[str, ...] = ()
    # The author numbers the Psalms as the Hebrew Bible does (Renan,
    # Spinoza). Against a Vulgate-numbered psalter, Psalms 10–147 then name
    # the neighbouring psalm, and almost always one that exists, so the
    # verse canon passes them and they bind the wrong text: Renan's "Ps.
    # XLII, 3" bound Sacy's 42:3, which is Hebrew 43:3 (#811). They are
    # renumbered to the target's psalm and emitted chapter-only
    # (:func:`_greek_psalm`); the verse is dropped, since no verse map can
    # be derived safely from the corpus.
    hebrew_psalms: bool = False
    # The author numbers verses outside the Psalms as the Hebrew Bible does
    # (Renan, Spinoza). A cite where Sacy's or the Vulgate's chapters begin
    # elsewhere is moved to the verse he means (#1050, #1067).
    hebrew_verses: bool = False
    # The locators, as printed, where that author uses the target's numbers
    # after all. Read off what each cite is about.
    target_numbered: frozenset[str] = frozenset()

    # Per-language configuration — set as plain class attributes on
    # subclasses, never per-instance.
    lexicon: ClassVar[dict[tuple[str | None, str], str]]
    cite_re: ClassVar[re.Pattern[str]]
    ambiguous_bare: ClassVar[frozenset[str]]
    # Prefixes that appear on a cite but do NOT disambiguate an
    # ambiguous abbrev (e.g. the Latin preposition "ad": "ad Cor" is
    # still 1-vs-2 Corinthians). Ordinal prefixes (I/II/III/…) are
    # absent from this set because they DO pin the number. Empty by
    # default — only the Latin subclass overrides it (issue #52).
    non_disambiguating_prefixes: ClassVar[frozenset[str]] = frozenset()
    # Abbrevs that double as ordinary words in this language, for
    # which the cite's *optional* trailing period is the only evidence
    # of citation intent ("Ex 3 modis" is prose; "Ex. 3-14" is a
    # cite). Empty by default — only the Latin subclass overrides it
    # (issue #508).
    word_collision: ClassVar[frozenset[str]] = frozenset()

    # Book numbers as OCR misprints them, to the numeral they stand for.
    # The regex says where one may be read; a cite read through this table
    # is a repair, so it is emitted at the ambiguous tier (#1057).
    misread_numerals: ClassVar[Mapping[str, str]] = {}
    # What follows a verse number whose second digit OCR broke, beyond the
    # letters of `_VERSE_RUNS_ON`, in this language's scans (#1061).
    broken_verse: ClassVar[re.Pattern[str] | None] = None

    @classmethod
    def canonical_abbr(cls, abbr: str) -> str:
        """The matched abbrev as this language's tables spell it.

        Identity by default. `scan` looks the result up in all three
        of ``lexicon``, ``ambiguous_bare`` and ``word_collision``, so a
        subclass whose regex can match more than one spelling of the
        same abbrev folds them here and leaves those tables with one
        entry per book. Only the Latin subclass overrides it (#511) —
        the vernacular regexes still require a capital initial, so for
        them there is nothing to fold.

        ``source_form_snapshot`` keeps the literal matched text; this
        affects lookup only."""

        return abbr

    def _resolve_book(self, m: re.Match[str]) -> tuple[str | None, str, str, int] | None:
        """``(prefix, abbr, book, span_start)`` for a match, or None.

        A prefix that pins no lexicon entry is not part of the cite. The
        Latin and French regexes admit a bare digit as an ordinal ("2
        Cor."), and a digit before a book that has no numbered sense is
        something else — an article number ("art. 3 Matth. 5-3") or a
        footnote ("3 Exodus 14: 21", Renan's "1. Matth., VIII, 3"). Dropping
        the whole cite on that miss is what lost them; it now falls back to
        the bare book, with the span starting at the book rather than at
        the stray number."""

        prefix = m.group("prefix")
        prefix = self.misread_numerals.get(prefix, prefix)
        abbr = self.canonical_abbr(m.group("abbr"))
        book = self.lexicon.get((prefix, abbr))
        if book is not None:
            return prefix, abbr, book, m.start()
        # Only for a book with no numbered sense. Before "Pet." or "Joh."
        # the digit IS the ordinal, and a miss is a gap in the table;
        # falling back would bind the bare default — 1 Peter, the Gospel
        # of John — which is #719's defect by another route.
        if prefix is None or abbr in self.ambiguous_bare:
            return None
        book = self.lexicon.get((None, abbr))
        if book is None:
            return None
        return None, abbr, book, m.start("abbr")

    def _is_ambiguous(self, prefix: str | None, abbr: str) -> bool:
        return abbr in self.ambiguous_bare and (
            prefix is None or prefix in self.non_disambiguating_prefixes
        )

    def _in_canon(self, book: str, chap: int, verse: int | None) -> str | None:
        """The SBL abbreviation if ``book chap[:verse]`` may exist in the
        target Bible, else None. A target the canon does not cover passes
        unchecked (#519)."""

        sbl = _sbl_abbr_for(book)
        if sbl is None:
            # Lexicon out of sync with the BCV table. Skipped silently
            # rather than raised — the rules pass processes thousands of
            # chunks and one missing entry shouldn't kill the batch.
            return None
        found = _verse_exists(_VERSE_CANON, self.target_author, sbl, chap, verse)
        return sbl if found is not False else None

    def _verse(self, m: re.Match[str], book: str, chap: int) -> tuple[int | None, int, bool] | None:
        """``(verse, span_end, repaired)`` for a match, or None when its
        verse token is not a number a verse can have.

        A verse whose digits run into a letter is dropped and the cite kept
        at chapter level: ``i`` stands for both 1 and 4 in these scans, so
        the letter cannot be read back. A verse split by a space is joined,
        but only onto a verse the target is known to have (#1049)."""

        raw = m.group("verse")
        if not raw:
            return None, m.end(), False
        verse = _parse_cite_num(raw)
        if verse is None:
            return None
        end = m.end("verse")
        broken = self.broken_verse is not None and self.broken_verse.match(m.string, end)
        if broken or _VERSE_RUNS_ON.match(m.string, end):
            return None, m.end(), False
        split = _VERSE_SPLIT.match(m.string, end) if len(raw) == 1 else None
        sbl = _sbl_abbr_for(book)
        if split is not None and sbl is not None:
            joined = int(raw + split[1])
            if _verse_exists(_VERSE_CANON, self.target_author, sbl, chap, joined):
                return joined, split.end(), True
        return verse, m.end(), False

    def _psalm_numbering_differs(self, book: str, chap: int) -> bool:
        return (
            self.hebrew_psalms
            and book == "Psalms"
            and self.target_author in _VULGATE_PSALTER
            and chap in _HEBREW_PSALMS_OFFSET
        )

    def _renumber_psalm(self, chap: int, verse: int | None) -> int | None:
        """The target psalm for a Hebrew-numbered cite, checked first
        against the Hebrew numbering it was written in."""

        if _verse_exists(_VERSE_CANON, _HEBREW_NUMBERED, "Ps", chap, verse) is False:
            return None
        return _greek_psalm(chap, verse)

    def _renumber_verse(self, book: str, chap: int, verse: int) -> tuple[int, int]:
        """The target's ``(chapter, verse)`` for the one the author wrote."""

        sbl = _sbl_abbr_for(book)
        if not self.hebrew_verses or sbl is None or f"{sbl} {chap}:{verse}" in self.target_numbered:
            return chap, verse
        if self.target_author == "Sacy":
            return to_sacy(sbl, chap, verse)
        return to_vulgate(sbl, chap, verse)

    def _locate(
        self, prefix: str | None, abbr: str, book: str, chap: int, verse: int | None
    ) -> tuple[str, str] | None:
        """``(book, sbl)`` for a cite whose verse exists, or None.

        When the default book of an ambiguous abbreviation has no such
        verse, the abbreviation's other numbered books are tried, and the
        cite moves to the one that has it — "ad Cor. 5-14" is 2 Cor 5:14,
        because 1 Cor 5 has 13 verses. Two or more fits, or none, and the
        cite is refused rather than guessed (#519)."""

        sbl = self._in_canon(book, chap, verse)
        if sbl is not None:
            return book, sbl
        if not self._is_ambiguous(prefix, abbr):
            return None
        alternates = {
            other
            for (p, a), other in self.lexicon.items()
            if a == abbr and p is not None and other != book
        }
        fits = [(b, s) for b in sorted(alternates) if (s := self._in_canon(b, chap, verse))]
        return fits[0] if len(fits) == 1 else None

    def scan(self, chunk: ChunkInfo) -> Iterable[Candidate]:
        if self.langs and chunk.lang not in self.langs:
            return
        # Don't fire on the target Bible's own chunks — Genesis
        # quoting Genesis isn't a useful cross-reference.
        if chunk.author == self.target_author:
            return
        yield from self._scan_pattern(chunk, self.cite_re)

    def _scan_pattern(self, chunk: ChunkInfo, pattern: re.Pattern[str]) -> Iterable[Candidate]:
        # Not `finditer`: a match that yields nothing must not consume the
        # text after its abbreviation. In "dicitur 2 Cor. 3-18" the Latin
        # regex first matches `dicitur 2` (a lowercase word and a number),
        # misses the lexicon, and `finditer` would resume past the `2` —
        # leaving "Cor. 3-18" to bind its bare default, 1 Cor (#719). The
        # next search starts right after the failed abbreviation instead,
        # so the digit is still there to be read as an ordinal.
        pos = 0
        while (m := pattern.search(chunk.text, pos)) is not None:
            cand = self._candidate(chunk, m)
            if cand is None:
                pos = m.end("abbr")
                continue
            pos = max(m.end(), cand.source_span_end or 0)
            yield cand

    def _candidate(self, chunk: ChunkInfo, m: re.Match[str]) -> Candidate | None:
        resolved = self._resolve_book(m)
        if resolved is None:
            return None
        prefix, abbr, book, start = resolved

        chap, chap_repaired = _chapter(m.group("chap"))
        if chap is None:
            return None
        read = self._verse(m, book, chap)
        if read is None:
            return None
        verse, end, verse_repaired = read
        if self._psalm_numbering_differs(book, chap):
            chap, verse = self._renumber_psalm(chap, verse), None
            if chap is None:
                return None
        if verse is not None:
            chap, verse = self._renumber_verse(book, chap, verse)

        located = self._locate(prefix, abbr, book, chap, verse)
        if located is None:
            return None
        book, sbl = located

        if verse is not None:
            target_locator = f"{sbl} {chap}:{verse}"
            conf = _CONF_FULL
        else:
            # Chapter-level locator (Latin, a French cite with a word for
            # the chapter, a renumbered psalm or a broken verse): no chunks.section will
            # match exactly (Bible sections are per-verse), so
            # the chunk binder leaves target_chunk_id NULL. The
            # row is still useful for "Aquinas cites Matthew 5
            # (no specific verse)" curation.
            target_locator = f"{sbl} {chap}"
            conf = _CONF_CHAPTER_ONLY

        numeral_repaired = m.group("prefix") in self.misread_numerals
        if self._is_ambiguous(prefix, abbr) or numeral_repaired or chap_repaired or verse_repaired:
            conf = _CONF_AMBIGUOUS

        # A word-collision abbrev without its period is prose as
        # far as the rule can tell, whether or not a verse follows.
        if abbr in self.word_collision and not _abbr_carried_period(m):
            conf = _CONF_AMBIGUOUS

        return Candidate(
            source_chunk_id=chunk.chunk_id,
            source_span_start=start,
            source_span_end=end,
            source_form_snapshot=chunk.text[start:end],
            target_author=self.target_author,
            target_work=book,
            target_locator=target_locator,
            reference_type="cites",
            confidence=conf,
            source_method="rule_strong" if conf >= 0.85 else "rule_weak",
        )
