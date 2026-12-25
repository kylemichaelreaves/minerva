"""Chunk granularity in the verse-drama parser (#176, batch 4-op).

``tei_drama.py`` emits one chunk per **leaf** ``<div type="textpart">`` and its
docstring states the intent: "scene-or-ode granularity (typically 10-80
lines), which is the right size for retrieval". The leaf unit does not deliver
that. Measured on the live index, this parser owns **39 of the 44** ragged
``.xml`` work/lang pairs — max/median chunk size within a work >= 20x:

    Euripides Heracles    eng   85 chunks  median   135  max 11,404   (84x)
    Sophocles Trachiniae  grc   35 chunks  median   263  max 10,862   (41x)
    Euripides Cyclops     grc   18 chunks  median   206  max 10,510   (51x)

The giant chunks are single leaf textparts spanning 200+ lines —
``lyric 1204-1425``, ``choral 205-496``, ``episode 82-355`` — because the
source's textpart nesting is uneven: some leaves are one lyric line, others
are a whole episode. 87 tragedian chunks exceed 8,000 characters.

The fix splits an oversized leaf at ``<sp>`` speech boundaries, which is the
natural dramatic unit and one the parser already understands (it derives
``speaker`` from the first ``<sp>``). A leaf that is already within budget is
untouched, so its ``chunk_id`` does not churn.

This is the parser's first chunking test; it had none.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pytest

from minerva.ingest import registry
from minerva.sources import tei_drama

_TEI_NS = "http://www.tei-c.org/ns/1.0"


def _speech(speaker: str, first: int, count: int, line_text: str) -> str:
    lines = "\n".join(f'<l n="{first + i}">{line_text} {first + i}</l>' for i in range(count))
    return f"<sp><speaker>{speaker}</speaker>\n{lines}\n</sp>"


def _play(inner: str) -> str:
    return (
        f'<TEI xmlns="{_TEI_NS}">'
        "<teiHeader><fileDesc><titleStmt><editor>E. Ditor</editor></titleStmt>"
        "<sourceDesc><date>1913</date></sourceDesc></fileDesc></teiHeader>"
        f'<text><body><div type="edition">{inner}</div></body></text>'
        "</TEI>"
    )


def _write(tmp_path: Path, inner: str) -> Path:
    p = tmp_path / "grc.xml"
    p.write_text(_play(inner), encoding="utf-8")
    return p


def _parse(path: Path):
    return list(
        tei_drama.parse_file(
            path, corpus="euripides", author="Euripides", lang="grc", work="Heracles"
        )
    )


def test_a_leaf_within_budget_is_one_chunk(tmp_path: Path) -> None:
    """The common case, and the churn guard: a textpart that is already the
    right size keeps being exactly one chunk."""

    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + _speech("ΣΙΛΗΝΟΣ", 1, 6, "γραμμη")
        + "</div>"
    )
    chunks = _parse(_write(tmp_path, inner))

    assert len(chunks) == 1
    assert chunks[0].section == "episode 1-6"


def test_an_oversized_leaf_splits_at_speech_boundaries(tmp_path: Path) -> None:
    """The defect. One leaf holding several long speeches became one chunk of
    200+ lines; it now becomes one chunk per speech group, each addressable by
    its own line range."""

    long_line = "ΓΡΑΜΜΗ " * 60  # ~420 chars per line
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + _speech("ΣΙΛΗΝΟΣ", 1, 12, long_line)
        + _speech("ΟΔΥΣΣΕΥΣ", 13, 12, long_line)
        + _speech("ΧΟΡΟΣ", 25, 12, long_line)
        + "</div>"
    )
    chunks = _parse(_write(tmp_path, inner))

    assert len(chunks) > 1, "oversized leaf was not split"
    assert all(len(c.text) <= tei_drama.MAX_CHUNK_CHARS for c in chunks), [
        len(c.text) for c in chunks
    ]
    # Every line stays addressable: the ranges tile the leaf without gaps.
    assert chunks[0].section is not None
    assert chunks[0].section.startswith("episode 1-")
    assert chunks[-1].section is not None
    assert chunks[-1].section.endswith("-36")


def test_split_chunks_carry_their_own_speaker(tmp_path: Path) -> None:
    """A split is only worth making if the pieces are correctly attributed —
    otherwise every piece inherits the leaf's first speaker and the speaker
    column becomes wrong for all but the first."""

    long_line = "ΓΡΑΜΜΗ " * 60
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + _speech("ΣΙΛΗΝΟΣ", 1, 12, long_line)
        + _speech("ΟΔΥΣΣΕΥΣ", 13, 12, long_line)
        + "</div>"
    )
    chunks = _parse(_write(tmp_path, inner))

    speakers = [c.speaker for c in chunks]
    assert speakers[0] == "ΣΙΛΗΝΟΣ"
    assert "ΟΔΥΣΣΕΥΣ" in speakers


def test_an_oversized_leaf_without_speeches_still_splits(tmp_path: Path) -> None:
    """Choral odes are bare ``<l>`` runs with no ``<sp>`` wrapper, so a
    speech-boundary rule alone would leave them whole — which is exactly the
    ``choral 205-496`` case measured on Trachiniae."""

    long_line = "ΓΡΑΜΜΗ " * 60
    lines = "\n".join(f'<l n="{i}">{long_line} {i}</l>' for i in range(1, 40))
    inner = f'<div type="textpart" subtype="choral" n="1">{lines}</div>'
    chunks = _parse(_write(tmp_path, inner))

    assert len(chunks) > 1, "choral ode with no <sp> was not split"
    assert all(len(c.text) <= tei_drama.MAX_CHUNK_CHARS for c in chunks)


def test_every_line_survives_the_split(tmp_path: Path) -> None:
    """The invariant that matters most: splitting must not drop text. The
    concatenated pieces contain every line number the leaf held."""

    long_line = "ΓΡΑΜΜΗ " * 60
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + _speech("ΣΙΛΗΝΟΣ", 1, 10, long_line)
        + _speech("ΟΔΥΣΣΕΥΣ", 11, 10, long_line)
        + _speech("ΧΟΡΟΣ", 21, 10, long_line)
        + "</div>"
    )
    chunks = _parse(_write(tmp_path, inner))

    joined = " ".join(c.text for c in chunks)
    for n in range(1, 31):
        assert f"ΓΡΑΜΜΗ {n}" in joined or f" {n}" in joined, f"line {n} lost"


def test_a_speechless_sp_does_not_invent_a_speaker(tmp_path: Path) -> None:
    """Not every ``<sp>`` carries a ``<speaker>`` — canonical-greekLit uses a
    bare ``<sp>`` for continuations and for choral interjections whose speaker
    is implied. Such a segment must contribute no speaker rather than raise or
    borrow the previous one, and the group falls back to the next segment that
    does name one."""

    long_line = "ΓΡΑΜΜΗ " * 60
    anon = "<sp>" + "\n".join(f'<l n="{i}">{long_line} {i}</l>' for i in range(1, 13)) + "</sp>"
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + anon
        + _speech("ΧΟΡΟΣ", 13, 12, long_line)
        + "</div>"
    )
    chunks = _parse(_write(tmp_path, inner))

    assert len(chunks) > 1
    assert chunks[0].speaker is None
    assert "ΧΟΡΟΣ" in [c.speaker for c in chunks]


# ── Footnotes (#1072) ───────────────────────────────────────────────
# Shape and wording from the English Alcestis, 112-120.
_ODE = (
    '<div type="textpart" subtype="strophe" n="1">'
    '<l n="112">one might steer a course, either to Lycia'
    '<note resp="Coleridge">To a shrine of Apollo.</note></l>'
    '<l n="115">or to the parched abodes<note resp="Coleridge">The temple of Zeus '
    "Ammon in the deserts of Libya.</note> of Ammon</l>"
    '<l n="120">to release the hapless lady’s soul<note/></l>'
    "</div>"
)


def test_a_footnote_is_not_part_of_the_speech(tmp_path: Path) -> None:
    body = [c for c in _parse(_write(tmp_path, _ODE)) if c.block_type is None]

    assert [c.text for c in body] == [
        "one might steer a course, either to Lycia or to the parched abodes of Ammon "
        "to release the hapless lady’s soul"
    ]
    assert body[0].section == "strophe 112-120"


def test_a_footnote_is_kept_as_a_note_on_its_line(tmp_path: Path) -> None:
    """Kept rather than dropped, as `tei.py` does, and cited by the line it
    comments on: a scene runs to 100 lines, so its range would not say which."""

    chunks = _parse(_write(tmp_path, _ODE))

    assert [(c.block_type, c.section, c.text) for c in chunks[1:]] == [
        ("note", "strophe 112", "To a shrine of Apollo."),
        ("note", "strophe 115", "The temple of Zeus Ammon in the deserts of Libya."),
    ]
    assert all(c.speaker is None for c in chunks[1:])
    assert len({c.chunk_id for c in chunks}) == 3


def test_a_footnote_outside_a_line_takes_the_scenes_range(tmp_path: Path) -> None:
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + _speech("A", 1, 2, "x")
        + "<note>An original stage direction.</note></div>"
    )
    note = _parse(_write(tmp_path, inner))[1]
    assert (note.block_type, note.section) == ("note", "episode 1-2")


def test_notes_follow_their_own_piece_of_a_split_scene(tmp_path: Path) -> None:
    long = "λόγος " * 30
    speeches = "".join(
        _speech("A", i * 40 + 1, 40, long).replace("</l>", f"<note>n{i}</note></l>", 1)
        for i in range(3)
    )
    inner = f'<div type="textpart" subtype="episode" n="1">{speeches}</div>'
    kinds = [c.block_type or "body" for c in _parse(_write(tmp_path, inner))]
    assert kinds == ["body", "note"] * 3


# ── Speeches beside a nested ode (#1073) ────────────────────────────
def _episode_with_ode() -> str:
    return (
        '<div type="textpart" subtype="episode" n="1">'
        "<stage>Enter Apollo</stage>"
        + _speech("APOLLO", 1, 3, "halls")
        + _speech("DEATH", 4, 2, "ah")
        + '<div type="textpart" subtype="strophe" n="1"><l n="6">ode 6</l></div>'
        + _speech("MAID", 7, 2, "alas")
        + "</div>"
    )


def test_speeches_around_a_nested_ode_are_emitted_in_order(tmp_path: Path) -> None:
    chunks = _parse(_write(tmp_path, _episode_with_ode()))

    assert [(c.section, c.speaker, c.text) for c in chunks] == [
        ("episode 1-5", "APOLLO", "halls 1 halls 2 halls 3 ah 4 ah 5"),
        ("strophe 6", None, "ode 6"),
        ("episode 7-8", "MAID", "alas 7 alas 8"),
    ]


def test_a_long_run_beside_an_ode_splits_like_any_scene(tmp_path: Path) -> None:
    long = "λόγος " * 30
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + "".join(_speech(s, i * 40 + 1, 40, long) for i, s in enumerate("ABC"))
        + '<div type="textpart" subtype="ode" n="1"><l n="121">x</l></div></div>'
    )
    chunks = _parse(_write(tmp_path, inner))
    assert [(c.section, c.speaker) for c in chunks] == [
        ("episode 1-40", "A"),
        ("episode 41-80", "B"),
        ("episode 81-120", "C"),
        ("ode 121", None),
    ]


def test_a_bare_line_between_speeches_survives_a_split(tmp_path: Path) -> None:
    """The English Agamemnon has one oversized scene of this shape."""

    long = "λόγος " * 30
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        + _speech("A", 1, 40, long)
        + '<l n="41">bare line</l>'
        + "<stage>Exit A</stage>"
        + _speech("B", 42, 40, long)
        + "</div>"
    )
    text = " ".join(c.text for c in _parse(_write(tmp_path, inner)))
    assert "bare line" in text
    assert "Exit A" not in text


def test_an_empty_line_before_the_first_scene_makes_no_chunk(tmp_path: Path) -> None:
    """Every Euripides file opens with ``<l n="0"/>`` outside any scene."""

    inner = '<l n="0"/>' + _episode_with_ode()
    assert _parse(_write(tmp_path, inner))[0].section == "episode 1-5"


def test_the_spaces_between_speeches_count_toward_the_budget(tmp_path: Path) -> None:
    """Pieces came out at 8,009 and 8,014 characters."""

    speech = "".join(f'<sp><l n="{i}">{"x" * 49}</l></sp>' for i in range(1, 331))
    inner = f'<div type="textpart" subtype="episode" n="1">{speech}</div>'
    chunks = _parse(_write(tmp_path, inner))
    assert max(len(c.text) for c in chunks) <= tei_drama.MAX_CHUNK_CHARS


# ── Review comments on PR 1074 ──────────────────────────────────────
def test_a_line_holding_only_a_footnote_keeps_the_footnote(tmp_path: Path) -> None:
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        '<sp><l n="12"><note>Line 12 is lost.</note></l></sp></div>'
    )
    chunks = _parse(_write(tmp_path, inner))
    assert [(c.section, c.block_type, c.text) for c in chunks] == [
        ("episode 12", "note", "Line 12 is lost.")
    ]


# ── What stands before the first scene (#1075) ──────────────────────
# Every Euripides file opens with a hidden, empty line 0 and then its cast list.
def _opening(notes: str) -> str:
    return '<milestone unit="card" n="1"/><l n="0"/>' + notes + _episode_with_ode()


def test_a_cast_list_is_not_a_footnote_to_line_zero(tmp_path: Path) -> None:
    inner = _opening("<note><p>Dramatis Personae</p><p>Apollo</p><p>Death</p></note>")
    first, *play = _parse(_write(tmp_path, inner))

    assert (first.block_type, first.section, first.speaker, first.text) == (
        "cast",
        "opening",
        None,
        "Dramatis Personae Apollo Death",
    )
    assert play == _parse(_write(tmp_path, _episode_with_ode()))


@pytest.mark.parametrize(
    "heading",
    [
        "Dramatis Personae",
        "Persons Represented",
        "τὰ τοῦ δράματος πρόσωπα",
        # The same words with the accents typed as separate characters.
        unicodedata.normalize("NFD", "τὰ τοῦ δράματος πρόσωπα"),
    ],
)
def test_each_heading_the_editions_use_marks_a_cast_list(tmp_path: Path, heading: str) -> None:
    inner = _opening(f"<note><p>{heading}</p><p>Agave</p></note>")
    assert _parse(_write(tmp_path, inner))[0].block_type == "cast"


def test_other_opening_matter_is_an_editors_note(tmp_path: Path) -> None:
    """The English Bacchae has both, in this order."""

    inner = _opening(
        "<note><p>Persons Represented</p><p>Agave</p></note>"
        "<note><p>The Argument.</p><p>Dionysus had made Thebes his abode.</p></note>"
    )
    assert [(c.block_type, c.section, c.text) for c in _parse(_write(tmp_path, inner))[:2]] == [
        ("cast", "opening", "Persons Represented Agave"),
        ("note", "opening", "The Argument. Dionysus had made Thebes his abode."),
    ]


def test_a_cast_list_wrapped_in_a_second_note_is_kept_once(tmp_path: Path) -> None:
    """The Greek Hecuba, whose outer note holds only the heading again."""

    heading = "<p>τὰ τοῦ δράματος πρόσωπα</p>"
    inner = _opening(f"<note>{heading}<note>{heading}<p>Ἑκάβη</p></note></note>")
    chunks = _parse(_write(tmp_path, inner))
    assert [c.text for c in chunks if c.block_type] == ["τὰ τοῦ δράματος πρόσωπα Ἑκάβη"]


@pytest.mark.parametrize(
    ("outer", "nested"),
    [("Coleridge writes:", "Sic."), ("Cf.", "Cf. Hecuba 12")],
)
def test_a_note_around_another_keeps_its_own_words(tmp_path: Path, outer: str, nested: str) -> None:
    inner = _opening(f"<note>{outer} <note>{nested}</note></note>")
    chunks = _parse(_write(tmp_path, inner))
    assert [c.text for c in chunks if c.block_type] == [outer, nested]


def test_a_note_in_a_scene_of_lost_lines_keeps_the_scenes_range(tmp_path: Path) -> None:
    """Only line 0 marks the opening; a silent scene later on does not."""

    inner = (
        _episode_with_ode()
        + '<div type="textpart" subtype="episode" n="2">'
        + '<l n="9"/><l n="10"/><note>Two lines are lost.</note></div>'
    )
    last = _parse(_write(tmp_path, inner))[-1]
    assert (last.block_type, last.section) == ("note", "episode 9-10")


def test_identical_footnotes_on_one_line_get_their_own_ids(tmp_path: Path) -> None:
    """They hash alike in the parser; ingest is what tells them apart (#707)."""

    play = tmp_path / "alcestis"
    play.mkdir()
    line = '<l n="1">a line<note>Ibid.</note> of verse<note>Ibid.</note></l>'
    inner = f'<div type="textpart" subtype="episode" n="1"><sp>{line}</sp></div>'
    (play / "eng.xml").write_text(_play(inner), encoding="utf-8")

    source = next(s for s in registry.INGEST_SOURCES if s.id == "euripides")
    chunks = list(source.iter_chunks(tmp_path))
    assert [c.text for c in chunks] == ["a line of verse", "Ibid.", "Ibid."]
    assert len({c.chunk_id for c in chunks}) == 3


# ── A misprint and its correction (#1079) ───────────────────────────
@pytest.mark.parametrize(
    ("line", "text"),
    [
        # Alcestis 605, Heracles 360 and Iphigenia in Aulis 265.
        (
            "will be <choice><sic>blesed</sic><corr>blessed</corr></choice> indeed",
            "will be blessed indeed",
        ),
        (
            "his <choice><corr>yellow</corr> <sic>auburn</sic></choice> hair",
            "his yellow hair",
        ),
        (
            "and <choice><corr>Adrastos</corr><sic>his brother</sic></choice> was with him",
            "and Adrastos was with him",
        ),
        # Oedipus at Colonus 801 and a note on Libation Bearers 695: no <choice>.
        (
            "μᾶλλον, <corr><add>ἐν</add><sic>ἐς</sic></corr> τῷ νῦν λόγῳ",
            "μᾶλλον, ἐν τῷ νῦν λόγῳ",
        ),
        ("their <corr><sic>fair</sic><reg>fine</reg></corr> revelry", "their fine revelry"),
        # Words after the misprint are the line's own.
        ("<corr><sic>a</sic>kept <reg>b</reg></corr>", "kept b"),
        ("<corr><reg>b</reg> one <sic>a</sic> two</corr>", "b one two"),
    ],
)
def test_only_the_correction_is_printed(tmp_path: Path, line: str, text: str) -> None:
    inner = (
        '<div type="textpart" subtype="episode" n="1">'
        f'<sp><l n="1">{line}<note>So {line}</note></l></sp></div>'
    )
    assert [c.text for c in _parse(_write(tmp_path, inner))] == [text, f"So {text}"]


@pytest.mark.parametrize(
    "line",
    [
        # 223 of these in the plays: words the editor doubts and does not mend.
        "ὦ <sic>δύσθεον</sic> μῖσος",
        # The English Ion marks four corrections without the words they replace.
        "<corr>Up mounts</corr> the smoke of myrrh",
        "the <choice><sic>only</sic></choice> reading",
    ],
)
def test_a_misprint_or_correction_alone_is_kept(tmp_path: Path, line: str) -> None:
    inner = f'<div type="textpart" subtype="episode" n="1"><sp><l n="1">{line}</l></sp></div>'
    words = unicodedata.normalize("NFC", re.sub(r"<[^>]+>", "", line))
    assert _parse(_write(tmp_path, inner))[0].text == words


# ── Notes by Perseus's own editors (#1077) ──────────────────────────
def test_a_note_by_perseus_names_perseus(tmp_path: Path) -> None:
    """Medea 945 and 1005 have one of each. Only Perseus is named: the
    other values are the edition's own translator, "editor" or "unknown"."""

    inner = (
        '<div type="textpart" subtype="episode" n="1"><sp><l n="1">a line'
        '<note resp="perseus">Attributed to Medea in the Greek.</note>'
        '<note resp="Coleridge">To a shrine.</note>'
        '<note resp="editor">Hermann reads otherwise.</note>'
        "<note>Unsigned.</note></l></sp></div>"
    )
    chunks = _parse(_write(tmp_path, inner))
    assert [c.note_author for c in chunks] == [None, "Perseus", None, None, None]
    assert {c.translator for c in chunks} == {"E. Ditor"}


def test_an_opening_note_by_perseus_names_perseus(tmp_path: Path) -> None:
    """The English Iphigenia in Tauris."""

    inner = _opening('<note resp="perseus">Adapted from the Coleridge translation.</note>')
    first = _parse(_write(tmp_path, inner))[0]
    assert (first.section, first.block_type, first.note_author) == ("opening", "note", "Perseus")


def test_who_wrote_a_note_does_not_change_its_id(tmp_path: Path) -> None:
    def ids(resp: str) -> list[str]:
        inner = _opening(f"<note{resp}>Adapted.</note>")
        return [c.chunk_id for c in _parse(_write(tmp_path, inner))]

    assert ids(' resp="perseus"') == ids("")
