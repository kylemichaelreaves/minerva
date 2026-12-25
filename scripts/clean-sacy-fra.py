#!/usr/bin/env python3
"""Repair misread letters and verse numbers in the French Sacy OSIS source
(#557, #1027).

Runs between ``perseus/download_sacy_fr.py`` and ``minerva ingest``, in
place and idempotently, over ``data/sacy/raw_fra/sacy.xml``.

**Why a script and not a one-line edit.** The issue originally proposed
correcting the two bad fields in the XML directly. That file is
gitignored (``.gitignore:13  data/*``), so an edit there reaches no PR,
no CI and no other checkout, and evaporates the moment the source is
re-downloaded — with the issue already closed against it.

The damage is one OCR confusion — capital ``I`` read as lowercase ``l``
or as ``1`` — landing in two places, which need two different
detectors. Ten verses in all, swept over every one of the file's 31,437
verses. Wrong verse *numbers* are a second kind of damage, below.

**Shape A — the verse number ate the text (1 verse).** In
``Lam.3.711``, the verse's own first word ``Il`` was read as ``11`` and
glued onto the verse number. Both halves of that event have to be
undone: the osisID becomes ``Lam.3.7`` and the leading ``Il`` goes back
on the text. Until then Lamentations 3:7 is simply missing from the
edition — every other edition in the corpus has it where the French
sits, and ``Lam 3:8`` through ``3:11`` all exist here.

**Shape B — the text kept the damage, the number is fine (9 verses).**
``Il``/``Ils`` read as ``ll``/``lls``. The range check that finds shape
A cannot see these at all. A literal match is safe because French has
no word ``ll`` or ``lls``.

Two detectors that look right and are not, recorded so nobody re-walks
them:

  * "osisID ends in three or more digits" — 79 hits, almost all Psalm
    118, which genuinely has 176 verses in this versification. Hence
    the *range* check below rather than a length check.
  * "verse number ends in ``11`` and the text starts lowercase" — 48
    hits, of which 47 are ordinary Sacy continuations (``Matt.2.11``,
    ``Luke.3.11``) that begin lowercase by style.

**Verse numbers (#1027).** The parser takes each verse's number from its
``osisID``, and these are wrong in the file itself:

  * Ezekiel 6 and 7 are one ``<chapter>``, so every later chapter's id is
    one low. The printed headings are right. Verse 7:1 is in a ``<title>``.
  * About 65 numbers are misread (``23, 21, 25`` for 23, 24, 25). The
    verses on either side give the number back.
  * 17 page headings ("Corinthiens 2") are filed as a chapter's verse 2.
  * Jeremiah 46:6–15 sit at the end of chapter 44.

Not repaired: verses the file simply lacks, and the Psalms, which it
divides differently from the Vulgate throughout.

Run:

    uv run python scripts/clean-sacy-fra.py

Role: workflow
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SACY_XML = REPO_ROOT / "data" / "sacy" / "raw_fra" / "sacy.xml"

# Highest plausible verse number in any chapter of any book. Psalm 118
# reaches 176 here, so the bar sits above that and well below the 711
# that a swallowed "Il" produces. A verse number *length* check would
# flag Psalm 118 instead of the damage.
_MAX_PLAUSIBLE_VERSE = 200

# Shape A: <verse osisID='Book.Chap.Verse'>text
_VERSE_OPEN_RE = re.compile(
    r"(<verse\s+osisID=(['\"])([A-Za-z0-9]+)\.(\d+)\.(\d+)\2[^>]*>)",
)

# Shape B: the verse text opening with a bare `ll` or `lls`. `\s` after
# the word is what keeps it from matching a real word that merely
# begins "ll" — and anchoring to `>` keeps it from touching `ll`
# occurring mid-verse inside an ordinary French word.
_LEADING_LL_RE = re.compile(r"(<verse\b[^>]*>)(lls?)(\s)")


def _repair_shape_a(text: str) -> tuple[str, int]:
    """Undo a verse number that swallowed a leading ``Il``.

    ``Lam.3.711`` → ``Lam.3.7``, and ``Il`` goes back on the front of
    the verse text. Only fires when the trailing digits are literally
    ``11`` *and* removing them leaves a plausible verse number, so a
    genuine verse 111 or 211 is untouched.
    """

    repaired = 0

    def _sub(match: re.Match[str]) -> str:
        nonlocal repaired
        whole, quote, book, chapter, verse = match.groups()
        if int(verse) <= _MAX_PLAUSIBLE_VERSE:
            return whole
        if not verse.endswith("11"):
            return whole
        real = verse[:-2]
        if not real or int(real) > _MAX_PLAUSIBLE_VERSE:
            return whole
        repaired += 1
        return f"<verse osisID={quote}{book}.{chapter}.{real}{quote}>Il "

    out = _VERSE_OPEN_RE.sub(_sub, text)
    # The replacement above emits "Il " immediately after the tag; the
    # damaged text began with a lowercase word ("a élevé"), so the
    # result reads "Il a élevé".
    return out, repaired


def _repair_shape_b(text: str) -> tuple[str, int]:
    """``ll``/``lls`` opening a verse → ``Il``/``Ils``."""

    repaired = 0

    def _sub(match: re.Match[str]) -> str:
        nonlocal repaired
        tag, word, space = match.groups()
        repaired += 1
        return f"{tag}I{word[1:]}{space}"

    return _LEADING_LL_RE.sub(_sub, text), repaired


# Stops at the next opening tag, so a chapter that is never closed does not
# send the search to the end of the file.
_CHAPTER_RE = re.compile(
    r"(?<![ \t])[ \t]*<chapter osisID='(\w+)\.(\d+)'>"
    r"[^<]*+(?:<(?!/?chapter\b)[^<]*+)*+</chapter>\n?"
)
_VERSE_RE = re.compile(r"<verse osisID='(\w+)\.(\d+)\.(\d+)'>([^<]*)")

# A page heading filed as a verse: the epistle's name and the next chapter.
_RUNNING_HEAD_RE = re.compile(
    r"(?<![ \t])[ \t]*<verse osisID='[^']+'>(?:Corinthiens|Thessaloniciens|Timothée) \d+</verse>\n?"
)

# Misread numbers whose neighbours do not settle them: two in a row, and a
# last verse with too high a number. By the damaged id and how its text opens.
_NAMED_REPAIRS = {
    ("Deut.1.15", "Au retour"): "Deut.1.45",
    ("Deut.1.16", "Ainsi vous avez séjourné"): "Deut.1.46",
    ("Neh.2.90", "Et je leur répondis"): "Neh.2.20",
}

_EZEKIEL_7 = "        <title>CHAPITRE VII</title>\n"
_EZEKIEL_7_1_RE = re.compile(r"<title>l (Le Seigneur m'adressa encore[^<]*)</title>")

_JEREMIAH_46_START = "<verse osisID='Jer.44.8'>Que les plus rapides"


def _renumber_chapter(chapter: str, book: str, old: int, new: int) -> str:
    return chapter.replace(f"osisID='{book}.{old}'", f"osisID='{book}.{new}'").replace(
        f"osisID='{book}.{old}.", f"osisID='{book}.{new}."
    )


def _repair_ezekiel(text: str) -> tuple[str, int]:
    """Split the merged chapters 6 and 7, and give each later chapter the
    number it is headed with."""

    merged = next(
        (
            m
            for m in _CHAPTER_RE.finditer(text)
            if m[1] == "Ezek" and m[2] == "6" and _EZEKIEL_7 in m[0]
        ),
        None,
    )
    if merged is None:
        return text, 0
    repaired = 0

    def _shift(m: re.Match[str]) -> str:
        nonlocal repaired
        if m[1] != "Ezek" or int(m[2]) < 6:
            return m[0]
        if m[2] == "6":
            first, second = m[0].split(_EZEKIEL_7)
            second = _EZEKIEL_7_1_RE.sub(r"<verse osisID='Ezek.6.1'>\1</verse>", second)
            second = _renumber_chapter(second, "Ezek", 6, 7)
            repaired += len(_VERSE_RE.findall(second))
            return f"{first}      </chapter>\n      <chapter osisID='Ezek.7'>\n{_EZEKIEL_7}{second}"
        repaired += len(_VERSE_RE.findall(m[0]))
        return _renumber_chapter(m[0], "Ezek", int(m[2]), int(m[2]) + 1)

    return _CHAPTER_RE.sub(_shift, text), repaired


def _repair_jeremiah_46(text: str) -> tuple[str, int]:
    """Move 46:6–15 from the end of chapter 44 to their place."""

    start = text.find(_JEREMIAH_46_START)
    if start == -1:
        return text, 0
    start = text.rindex("\n", 0, start) + 1
    end = text.rindex("\n", 0, text.index("</chapter>", start)) + 1
    numbers = iter(range(6, 16))
    block, moved = _VERSE_RE.subn(
        lambda m: f"<verse osisID='Jer.46.{next(numbers)}'>{m[4]}", text[start:end]
    )
    text = text[:start] + text[end:]
    after = text.index("\n", text.index("<verse osisID='Jer.46.5'>")) + 1
    return text[:after] + block + text[after:], moved


def _true_number(previous: int, printed: int, following: int | None) -> int:
    """The number of a verse printed ``printed`` between two others. Only a
    gap of exactly one verse, or a last verse that runs backwards, says
    what it must be; anything else is left as printed, since the file also
    lacks verses."""

    if following is None:
        return previous + 1 if printed <= previous else printed
    return previous + 1 if following == previous + 2 else printed


def _repair_sequence(text: str) -> tuple[str, int]:
    """Give back the verse numbers OCR misread."""

    repaired = 0

    def _chapter(m: re.Match[str]) -> str:
        nonlocal repaired
        verses = list(_VERSE_RE.finditer(m[0]))
        out, pos, previous = [], 0, 0
        for i, v in enumerate(verses):
            printed = int(v[3])
            named = next(
                (
                    new
                    for (old, opening), new in _NAMED_REPAIRS.items()
                    if old == ".".join(v.group(1, 2, 3)) and v[4].startswith(opening)
                ),
                None,
            )
            if named is not None:
                number = int(named.rsplit(".", 1)[1])
            else:
                following = int(verses[i + 1][3]) if i + 1 < len(verses) else None
                number = _true_number(previous, printed, following)
            if number != printed:
                out += [m[0][pos : v.start(3)], str(number)]
                pos = v.end(3)
                repaired += 1
            previous = number
        return "".join(out) + m[0][pos:]

    return _CHAPTER_RE.sub(_chapter, text), repaired


def repair_text(text: str) -> tuple[str, int]:
    """Apply every repair. Returns the new text and the number of verses
    changed. Idempotent: a repaired verse matches no detector."""

    text, repaired = _repair_shape_a(text)
    # Page headings go first: they would read as a chapter's last verse.
    text, dropped = _RUNNING_HEAD_RE.subn("", text)
    repaired += dropped
    for repair in (_repair_shape_b, _repair_ezekiel, _repair_jeremiah_46, _repair_sequence):
        text, n = repair(text)
        repaired += n
    return text, repaired


def main() -> int:
    if not SACY_XML.is_file():
        print(f"Sacy OSIS source not found: {SACY_XML}", file=sys.stderr)
        print(
            "Fetch it first: uv run python perseus/download_sacy_fr.py",
            file=sys.stderr,
        )
        return 1
    text = SACY_XML.read_text(encoding="utf-8")
    out, repaired = repair_text(text)
    if repaired:
        SACY_XML.write_text(out, encoding="utf-8")
    print(
        f"  {SACY_XML.name}: {repaired} verse(s) repaired "
        f"(expected 1246 on a fresh download, 0 once repaired)",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
