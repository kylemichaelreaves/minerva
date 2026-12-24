"""Parser for verse-drama TEI P5 files from PerseusDL/canonical-greekLit.

The Greek tragedians (Aeschylus / Sophocles / Euripides) and the
English Loeb translations of their plays are encoded as TEI P5 with
EpiDoc. The body structure differs from prose treatises (which
``tei_p5.py`` handles) in three concrete ways:

1. **Text content is `<l n="N">` line elements**, not `<p>` paragraphs.
   Each line is numbered with the standard scholarly line count, so
   a citation reads "Soph. OT 873" not "Soph. OT, ¶12".
2. **`<sp>` blocks carry speaker attribution** via a `<speaker>`
   element. Tragedies and dialogues both use `<sp>`, but tragedy lines
   are tagged individually; in Plato they sit inside `<p>` paragraphs.
3. **Choral material lives in nested `<lg>` line groups** (strophe /
   antistrophe / epode). The line-numbering convention treats these
   as continuous with the spoken dialogue, so we ignore the `<lg>`
   wrapper and just gather every `<l>` in document order.

Chunking
--------
One chunk per **run**: the children of a ``<div type="textpart">`` up to
the next textpart nested in it. A textpart with none inside is one run; an
episode that holds an ode gives the speeches before it, the ode, and the
speeches after it. The nested textparts used to be the only thing emitted,
which lost every speech beside an ode, 14% of the lines (#1073). The aim is
scene-or-ode granularity — a whole choral ode is one unit of meaning, a
single line is not.

**A run over ``MAX_CHUNK_CHARS`` is split** at ``<sp>`` speech
boundaries, or at line boundaries for choral odes that have no ``<sp>``
(#176). This paragraph used to claim the leaf unit gives "typically
10–80 lines"; it does not, because the source's textpart nesting is
uneven. Measured on the live index before the split landed, this parser
owned **39 of the 44** ragged ``.xml`` work/lang pairs — single leaves
spanning 200+ lines, such as ``lyric 1204-1425`` (11,404 chars) and
``choral 205-496`` (10,862) — while the median chunk in the same works
was a couple of hundred characters. A leaf already within budget is
emitted whole, so only the oversized ones churn their ``chunk_id``.

The chunk's ``section`` is ``"{subtype} {first}-{last}"`` (e.g.
``"lyric 217-247"``). When the subtype is missing or ``unknown``,
we fall back to just the line range. The dominant speaker (first
attested in the chunk) is captured in ``speaker``.

Footnotes (``<note>``) follow their scene as ``block_type="note"`` chunks,
each cited by the line it comments on (``"strophe 115"``). Notes before the
first scene are cited as ``"opening"``: Euripides's cast lists
(``block_type="cast"``), one plot summary and one editor's remark (#1075).
A note marked ``resp="perseus"`` names Perseus in ``note_author``; without it,
the credit goes to the edition's translator (#1077).

Where the source gives a misprint and its correction, only the correction is
printed (#1079).

Hard-coded author/corpus/lang as parameters
-------------------------------------------
Unlike ``tei_p5.py`` (which hard-codes Aristotle), this parser takes
``corpus`` / ``author`` / ``lang`` from the caller so the same code
serves all three tragedians + their English translations.
"""

from __future__ import annotations

import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from functools import partial
from pathlib import Path

from minerva.sources.tragedians import find_play
from minerva.tei import (
    Chunk,
    _make_chunk_id,
    _norm_text,
    guarded_parse_file,
    text_excluding,
)

from ..xml_safe import parse as _parse_xml

_NS = {"tei": "http://www.tei-c.org/ns/1.0"}


_SPEAKER_TAG = "{http://www.tei-c.org/ns/1.0}speaker"
_STAGE_TAG = "{http://www.tei-c.org/ns/1.0}stage"
_SP_TAG = "{http://www.tei-c.org/ns/1.0}sp"
_DIV_TAG = "{http://www.tei-c.org/ns/1.0}div"
_NOTE_TAG = "{http://www.tei-c.org/ns/1.0}note"
_NOT_SPOKEN = frozenset({_SPEAKER_TAG, _STAGE_TAG, _NOTE_TAG})
_SIC_TAG = "{http://www.tei-c.org/ns/1.0}sic"
_PAIR_TAGS = ("{http://www.tei-c.org/ns/1.0}choice", "{http://www.tei-c.org/ns/1.0}corr")


def _drop_misprints(root: ET.Element) -> None:
    """Remove each ``<sic>`` whose correction stands beside it (#1079).

    Nine pairs are in a ``<choice>`` and two in a ``<corr>`` that holds both.
    A ``<sic>`` anywhere else is a reading the editor doubts and does not mend,
    so it is all there is and stays."""

    for tag in _PAIR_TAGS:
        for pair in root.iter(tag):
            children = list(pair)
            if all(child.tag == _SIC_TAG for child in children):
                continue
            for child in children:
                if child.tag == _SIC_TAG:
                    # Emptied, not removed: removing it would take the words
                    # after it as well.
                    tail = child.tail
                    child.clear()
                    child.tail = tail


def _text_of(elem: ET.Element) -> str:
    """All text content beneath ``elem``, whitespace-normalised.

    Excludes ``<speaker>`` (the character name belongs in the chunk's
    ``speaker`` column, not its body), ``<stage>`` (editorial stage
    directions aren't part of the line-numbered text) and ``<note>`` (a
    footnote, emitted as its own chunk: see ``_notes_of``). Uses the shared
    child-walk extractor so inline stage directions don't drop the prose
    that follows them."""

    if elem.tag in _NOT_SPOKEN:
        return ""
    return _norm_text(text_excluding(elem, _NOT_SPOKEN))


#: Size above which a leaf textpart is split into several chunks (#176).
#:
#: The leaf ``<div type="textpart">`` was the sole chunk unit, on the stated
#: assumption that it gives "scene-or-ode granularity (typically 10-80 lines)".
#: The source's nesting is uneven, so that holds for some leaves and not
#: others: measured on the live index, this parser owns 39 of the 44 ragged
#: `.xml` work/lang pairs, and 87 tragedian chunks exceed 8,000 characters —
#: single leaves spanning 200+ lines (`lyric 1204-1425`, `choral 205-496`).
#:
#: 8,000 is the granularity gate's own per-chunk ceiling
#: (`data/authors/manifest.yaml`), so a leaf at or under it is already
#: acceptable and is left alone — which keeps its `chunk_id` stable, since the
#: id hashes `section` and `text[:120]`. Only oversized leaves churn.
MAX_CHUNK_CHARS = 8000


def _joined_length(segments: list[ET.Element]) -> int:
    """Characters these take up in a chunk, with the space after each one."""

    return sum(len(t) + 1 for t in map(_text_of, segments) if t)


def _packed(segments: list[ET.Element]) -> list[list[ET.Element]]:
    """Greedily group consecutive segments into runs under the budget.

    Greedy rather than balanced on purpose: a reader citing a line wants the
    surrounding speech intact, and packing in document order keeps each group
    contiguous so its line range stays a single ``first-last`` span. A single
    segment larger than the budget becomes its own group rather than being
    broken mid-speech — splitting inside a speech would produce a chunk with no
    honest speaker and a range that misrepresents it.
    """

    groups: list[list[ET.Element]] = []
    current: list[ET.Element] = []
    size = 0
    for seg in segments:
        seg_len = _joined_length([seg])
        if current and size + seg_len > MAX_CHUNK_CHARS:
            groups.append(current)
            current, size = [], 0
        current.append(seg)
        size += seg_len
    if current:
        groups.append(current)
    return groups


def _gather_lines(elem: ET.Element) -> list[ET.Element]:
    """All ``<l>`` elements at any depth below ``elem``, in document
    order. We don't need to preserve the ``<sp>`` / ``<lg>`` wrappers
    in the chunk text — the line numbers carry the addressable
    citation, and the speaker is derived separately."""

    return list(elem.iter("{http://www.tei-c.org/ns/1.0}l"))


#: ``section`` of what stands before the first scene.
_OPENING = "opening"

#: How the editions head a cast list. Euripides's are plain ``<note>``
#: elements, so the heading is all that tells one from an editor's remark.
_CAST_HEADINGS = ("Dramatis Personae", "Persons Represented", "τὰ τοῦ δράματος πρόσωπα")


def _opening_type(text: str) -> str:
    """``cast`` for a cast list, ``note`` for anything else before the play."""

    return "cast" if unicodedata.normalize("NFC", text).startswith(_CAST_HEADINGS) else "note"


def _note_text(note: ET.Element) -> str:
    """The words of ``note``, less those of a note nested in it.

    The nested one is emitted by itself. The Greek *Hecuba* wraps its cast list
    in a second note that holds only the heading; that one has no text."""

    if note.find(".//tei:note", _NS) is None:
        return _norm_text(" ".join(note.itertext()))
    own = _norm_text(text_excluding(note, frozenset({_NOTE_TAG})))
    return "" if unicodedata.normalize("NFC", own) in _CAST_HEADINGS else own


def _note_author(note: ET.Element) -> str | None:
    """``Perseus`` for a note by its editors, else ``None``.

    The other values name the edition's own translator, or nobody."""

    return "Perseus" if note.get("resp") == "perseus" else None


def _notes_of(
    group: list[ET.Element], lines: list[ET.Element]
) -> Iterator[tuple[str | None, str, str | None]]:
    """``(line number, text, author)`` for each footnote in ``group``.

    The number is that of the ``<l>`` the note sits in, or ``None`` for a note
    between lines."""

    line_of = {note: ln.get("n") for ln in lines for note in ln.iter(_NOTE_TAG)}
    for seg in group:
        for note in seg.iter(_NOTE_TAG):
            text = _note_text(note)
            if text:
                yield line_of.get(note), text, _note_author(note)


def _first_speaker(elem: ET.Element) -> str | None:
    """First ``<speaker>`` text found in document order beneath
    ``elem``. Tragedy speakers can change inside a single textpart
    (an episode has multiple ``<sp>`` turns), but the first speaker
    is the most useful single label for the chunk."""

    sp = elem.find(".//tei:sp/tei:speaker", _NS)
    if sp is None:
        return None
    text = _norm_text(" ".join(sp.itertext()))
    return text or None


def _segment_speaker(seg: ET.Element) -> str | None:
    """Speaker for one split segment.

    ``_first_speaker`` searches for a *descendant* ``<sp>``, which is right for
    a textpart and wrong for a segment that **is** an ``<sp>`` — there the
    ``<speaker>`` is a direct child and the descendant search finds nothing.
    Both shapes occur: speech segments are ``<sp>``, choral segments are bare
    ``<l>`` with no speaker at all.
    """

    if seg.tag == _SP_TAG:
        own = seg.find("tei:speaker", _NS)
        if own is not None:
            text = _norm_text(" ".join(own.itertext()))
            return text or None
        return None
    return _first_speaker(seg)


def _line_range(lines: list[ET.Element]) -> tuple[str | None, str | None]:
    """Return ``(first_n, last_n)`` for the line range covered by
    these elements. Lines without a numeric ``@n`` are skipped — they
    occur for editorial stage directions and choral lacunae."""

    numbered = [ln.get("n", "").strip() for ln in lines if (ln.get("n") or "").strip()]
    if not numbered:
        return None, None
    return numbered[0], numbered[-1]


def _is_textpart(elem: ET.Element) -> bool:
    return elem.tag == _DIV_TAG and elem.get("type") == "textpart"


def _runs(elem: ET.Element) -> Iterator[tuple[str | None, list[ET.Element]]]:
    """``(subtype, children)`` for each run of ``elem``'s own children between
    the textparts nested in it, and for theirs, in document order.

    Every child lands in exactly one run, so no line can be skipped."""

    run: list[ET.Element] = []
    for child in elem:
        if _is_textpart(child):
            if run:
                yield elem.get("subtype"), run
            run = []
            yield from _runs(child)
        else:
            run.append(child)
    if run:
        yield elem.get("subtype"), run


def _format_section(
    subtype: str | None,
    first_line: str | None,
    last_line: str | None,
) -> str | None:
    """Locator like ``"episode 217-247"``. Single-line chunks (rare —
    fragments / stage directions) collapse to ``"episode 217"``. When
    no subtype is set we fall back to the raw line range so the
    citation is still useful."""

    label = (subtype or "").strip() or None
    if first_line and last_line:
        rng = first_line if first_line == last_line else f"{first_line}-{last_line}"
        return f"{label} {rng}" if label else rng
    return label


def parse_file(
    path: Path,
    *,
    corpus: str,
    author: str,
    lang: str,
    work: str,
    citation_system: str | None = None,
) -> Iterator[Chunk]:
    """Parse one canonical-greekLit verse-drama TEI P5 file into Chunks.

    ``work`` is the canonical play title (e.g. ``"Oedipus Tyrannus"``).
    ``citation_system`` overrides the corpus default when present —
    most callers can leave this ``None`` and let the corpus map decide.
    """

    tree = _parse_xml(path)
    root = tree.getroot()
    _drop_misprints(root)
    edition = root.find("tei:text/tei:body/tei:div", _NS)
    if edition is None:
        print(
            f"tei_drama: {path.name!r}: no edition root at text/body/div — skipping file",
            file=sys.stderr,
        )
        return

    # Editor / translator metadata. For Greek originals the editor name
    # gets recorded; for English, the translator is the named
    # contributor. Both come from ``<titleStmt><editor>`` in canonical-
    # greekLit's encoding convention.
    editor_el = root.find(
        "tei:teiHeader/tei:fileDesc/tei:titleStmt/tei:editor",
        _NS,
    )
    editor_name = editor_el.text.strip() if editor_el is not None and editor_el.text else None
    date_el = root.find(
        "tei:teiHeader/tei:fileDesc/tei:sourceDesc//tei:date",
        _NS,
    )
    year = date_el.text.strip() if date_el is not None and date_el.text else None

    chunk = partial(
        _drama_chunk,
        path=path,
        corpus=corpus,
        author=author,
        work=work,
        lang=lang,
        translator=editor_name,
        edition_year=year,
        citation_system=citation_system,
    )
    for subtype, run in _runs(edition):
        # One chunk per run while it is within budget; an oversized one is
        # split at speech boundaries (#176); see `MAX_CHUNK_CHARS`.
        within = _joined_length(run) <= MAX_CHUNK_CHARS
        for group in [run] if within else _packed(run):
            yield from _group_chunks(group, subtype, chunk)


def _group_chunks(
    group: list[ET.Element], subtype: str | None, chunk: Callable[..., Chunk]
) -> Iterator[Chunk]:
    """The speech in ``group`` as one chunk, then one per footnote in it."""

    lines = [ln for seg in group for ln in _gather_lines(seg)]
    if not lines:
        return
    section = _format_section(subtype, *_line_range(lines))
    text = _norm_text(" ".join(t for t in map(_text_of, group) if t))
    if text:
        # Per group, not per run: every piece but the first would otherwise
        # inherit the run's opening speaker and be attributed to a character
        # who does not speak in it.
        speaker = next((s for s in map(_segment_speaker, group) if s), None)
        yield chunk(section=section, speaker=speaker, text=text)
    # Every Euripides file has a hidden, empty line 0 before its first scene.
    opening = not text and _line_range(lines)[0] == "0"
    # The translator's or editor's words, not the playwright's (#1072).
    for line, note, note_author in _notes_of(group, lines):
        if opening:
            where, block_type = _OPENING, _opening_type(note)
        else:
            where = _format_section(subtype, line, line) if line else section
            block_type = "note"
        yield chunk(
            section=where,
            speaker=None,
            text=note,
            block_type=block_type,
            note_author=note_author,
        )


def _drama_chunk(
    *,
    path: Path,
    corpus: str,
    author: str,
    work: str,
    lang: str,
    section: str | None,
    speaker: str | None,
    text: str,
    translator: str | None,
    edition_year: str | None,
    citation_system: str | None,
    block_type: str | None = None,
    note_author: str | None = None,
) -> Chunk:
    """Build one drama Chunk. Extracted so the split path and the
    single-leaf path cannot drift in what they put in the id."""

    chunk_id = _make_chunk_id(
        path.name,
        work,
        lang,
        "",
        section or "",
        speaker or "",
        # Only for a note, so the ids of the speeches do not move.
        *([block_type] if block_type else []),
        text[:120],
    )
    return Chunk(
        chunk_id=chunk_id,
        corpus=corpus,
        author=author,
        work=work,
        lang=lang,
        section=section,
        book=None,
        page=None,
        speaker=speaker,
        text=text,
        source_file=path.name,
        translator=translator,
        edition_year=edition_year,
        citation_system=citation_system,
        block_type=block_type,
        note_author=note_author,
    )


# ── Directory-level driver ───────────────────────────────────────


# Filename → ISO 639-3 language code. The downloader writes
# ``{lang}.xml`` per the LANG_SUFFIX_CANDIDATES table, so the mapping
# is just file-stem → code.
_LANG_BY_FILENAME: dict[str, str] = {
    "grc.xml": "grc",
    "eng.xml": "eng",
}


def parse_dir(path: Path, *, corpus: str, author: str) -> Iterator[Chunk]:
    """Walk ``raw_xml_<corpus>/<play_slug>/{grc,eng}.xml`` and emit
    chunks for every play file found.

    ``corpus`` is the lower-case author slug (``"aeschylus"`` etc.) —
    matches the ``Chunk.corpus`` column and the directory name under
    ``perseus/``. ``author`` is the display name (``"Aeschylus"``).

    Unknown subdirectories (e.g. stray scratch files) are skipped
    with a warning rather than raising — the ingest CLI runs in batch
    over many corpora and one orphaned dir shouldn't abort the run."""

    if not path.is_dir():
        return

    for play_dir in sorted(path.iterdir()):
        if not play_dir.is_dir():
            continue
        play = find_play(corpus, play_dir.name)
        if play is None:
            # The slug isn't in the canonical catalogue. Most likely an
            # editorial mistake (typo, half-applied rename). Skip with
            # a print so it surfaces in the ingest log but doesn't
            # block the rest.
            print(f"  ⚠ skipping {play_dir.name}: not in tragedians.TRAGEDIANS[{corpus!r}]")
            continue
        for xml_file in sorted(play_dir.iterdir()):
            lang = _LANG_BY_FILENAME.get(xml_file.name)
            if lang is None:
                continue
            yield from guarded_parse_file(
                corpus,
                xml_file,
                lambda f=xml_file, ln=lang, w=play.title: parse_file(
                    f, corpus=corpus, author=author, lang=ln, work=w
                ),
            )
