"""Tests for `minerva.corpus` — splitters, chrome detection, and the
file→work dispatch table.

All fixture text is invented, not from real Hegel/Kant translations. Real
extraction is exercised manually by `minerva ingest` against the user's
local files; we don't ship those into the test tree.
"""

from __future__ import annotations

import dataclasses
from pathlib import Path

import pytest

from minerva import corpus as corpus_parse
from minerva import corpus_works
from minerva.authors import hegel_works
from minerva.corpus import split_paragraphic

# ---------- _detect_page_chrome ----------


def test_detect_page_chrome_flags_repeating_top_and_bottom_lines():
    pages = [
        ["Running header", "real content " + str(i), "more content", "Page footer"]
        for i in range(8)
    ]
    chrome = corpus_parse._detect_page_chrome(pages, threshold=0.5)
    assert "Running header" in chrome
    assert "Page footer" in chrome
    # Per-page distinct lines should NOT be flagged.
    assert "real content 3" not in chrome


def test_detect_page_chrome_returns_empty_for_short_books():
    pages = [["a", "b"], ["c", "d"]]
    assert corpus_parse._detect_page_chrome(pages) == set()


def test_detect_page_chrome_ignores_long_lines():
    long_line = "x" * 200
    pages = [[long_line, "v"], [long_line, "v"], [long_line, "v"], [long_line, "v"]]
    # Long lines are filtered out before counting (not chrome shape).
    assert long_line not in corpus_parse._detect_page_chrome(pages)


# ---------- split_by_section ----------


def _make_work(locator: str, code: str = "x") -> corpus_works.CorpusWork:
    return corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code=code,
        title="Test CorpusWork",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator=locator,
    )


# Section bodies in the real corpus are 136+ chars; the splitter
# enforces a minimum to suppress cross-reference artifacts. Test
# fixtures use realistic-length bodies so they pass the filter.
_BODY_A = "The first body of a section, long enough to exceed the minimum-body filter that drops cross-reference artifacts."
_BODY_B = "The second body is similarly substantive prose, the kind of paragraph Hegel actually writes inside a numbered section."
_BODY_C = "And the third body contains yet another long, complete-sentence piece of section text, also above the minimum threshold."


def test_split_by_section_emits_one_chunk_per_marker(tmp_path: Path):
    text = f"Front matter we drop.\n\n§1\n{_BODY_A}\n\n§2\n{_BODY_B}\n\n§3\n{_BODY_C}\n"
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§2", "§3"]
    assert chunks[0].text == _BODY_A
    assert chunks[2].text == _BODY_C


def test_split_by_section_handles_whitespace_after_marker(tmp_path: Path):
    text = f"§ 17\n{_BODY_A}\n\n§  18\n{_BODY_B}"
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§17", "§18"]


def test_split_by_section_skips_empty_bodies(tmp_path: Path):
    text = f"§1\n   \n§2\n{_BODY_A}\n"
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§2"]


def test_split_by_section_ignores_inline_references(tmp_path: Path):
    """Inline cross-references like 'see §44' must not start a new chunk."""
    text = (
        f"§1\n"
        f"{_BODY_A} this body refers to §44 and §123 inline; those should not split.\n\n"
        f"§2\n"
        f"{_BODY_B}\n"
    )
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§2"]
    assert "§44" in chunks[0].text  # inline ref preserved in body


def test_split_by_section_drops_crossref_artifacts(tmp_path: Path):
    """Body bodies under `_SECTION_MIN_BODY` chars are dropped — they
    indicate the §-match is an inline cross-reference like
    `(see §6 above)` that got broken across lines during extraction."""
    text = (
        f"§1\n{_BODY_A}\n\n"
        # Below: tiny body simulating a cross-ref artifact that escaped
        # the line-break repair pass.
        f"§99\nabove)\n\n"
        f"§2\n{_BODY_B}\n"
    )
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§2"]


def test_split_by_section_repairs_crossref_linebreaks(tmp_path: Path):
    """Inline cross-refs like `(see\\n§ 6\\nabove)` get rejoined onto a
    single line so the §-marker is no longer at start-of-line. This
    prevents the real §1 body from being truncated by the spurious §6
    match."""
    text = (
        f"§1\n{_BODY_A} The drives are mentioned (see\n§ 6\nabove)\n"
        "for further determination, and the will is determined.\n\n"
        f"§2\n{_BODY_B}\n"
    )
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§2"]
    # §1's body includes everything through the cross-ref repair point.
    assert "see § 6 above" in chunks[0].text  # repaired onto one line
    assert "§ 6" in chunks[0].text  # cross-ref preserved as content


# ---------- split_by_paragraph ----------


def test_split_by_paragraph_finds_pinkard_style_numbering(tmp_path: Path):
    text = "preface\n\n1. body of one\n2. body of two\n3. body of three\n"
    chunks = list(
        corpus_parse.split_by_paragraph(text, _make_work("paragraph"), tmp_path / "x.pdf")
    )
    assert [c.section for c in chunks] == ["¶1", "¶2", "¶3"]
    assert chunks[1].text == "body of two"


def test_split_by_paragraph_dedupes_repeated_numbers(tmp_path: Path):
    # Mis-extraction can repeat a number; we keep the first occurrence only.
    text = "1. real first\n2. real second\n2. spurious dup\n"
    chunks = list(
        corpus_parse.split_by_paragraph(text, _make_work("paragraph"), tmp_path / "x.pdf")
    )
    assert [c.section for c in chunks] == ["¶1", "¶2"]


def test_split_by_paragraph_returns_nothing_when_no_markers(tmp_path: Path):
    chunks = list(
        corpus_parse.split_by_paragraph(
            "no numbering here", _make_work("paragraph"), tmp_path / "x.pdf"
        )
    )
    assert chunks == []


def test_split_by_paragraph_honors_max_section_cap(tmp_path: Path):
    """Numbers above max_section are rejected as spurious (page numbers etc.)."""
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x",
        title="Test",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="paragraph",
        max_section=10,
    )
    text = "1. real\n\n2. real\n\n9999. spurious page number\n\n3. real third\n"
    chunks = list(corpus_parse.split_by_paragraph(text, work, tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["¶1", "¶2", "¶3"]


def test_split_by_section_honors_max_section_cap(tmp_path: Path):
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x",
        title="Test",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="section",
        max_section=20,
    )
    text = f"§1\n{_BODY_A}\n\n§19\n{_BODY_B}\n\n§9999\n{_BODY_C}\n\n§20\n{_BODY_A}\n"
    chunks = list(corpus_parse.split_by_section(text, work, tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§19", "§20"]


def test_split_by_section_honors_min_section_floor(tmp_path: Path):
    """Partial-volume editions (e.g. Encyclopedia Part III: §§377-577) need a
    floor as well as a ceiling, since OCR noise can hit low-numbered §-shapes
    in front matter or at page boundaries."""
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x",
        title="Test",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="section",
        min_section=377,
        max_section=577,
    )
    text = f"§40\n{_BODY_A}\n\n§377\n{_BODY_B}\n\n§578\n{_BODY_C}\n\n§500\n{_BODY_A}\n"
    chunks = list(corpus_parse.split_by_section(text, work, tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§377", "§500"]


# ---------- split_by_chapter ----------


def test_split_by_chapter_uses_heading_plus_paragraph_index(tmp_path: Path):
    text = (
        "preface text we keep\n\n"
        "CHAPTER ONE\n\n"
        "para a of chapter one\n\n"
        "para b of chapter one\n\n"
        "CHAPTER TWO\n\n"
        "para a of chapter two\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    sections = [c.section for c in chunks]
    # Heading labels are now title-cased rather than left in the source's caps.
    assert "Chapter One, ¶1" in sections
    assert "Chapter One, ¶2" in sections
    assert "Chapter Two, ¶1" in sections
    # Front matter is preserved with no heading (some translations leave the
    # major chapter heads outside _HEADING_RE's net, so dropping the leading
    # region would lose chapters worth of body text).
    assert "¶1" in sections  # unlabeled front-matter chunk
    assert any("preface text we keep" in c.text for c in chunks)


def test_split_by_chapter_tags_editorial_sections(tmp_path: Path):
    """Bodies under editor / translator headings ("Editorial Introduction",
    "Glossary", "Bibliography") are kept but tagged `block_type='editorial'`
    — so they can be attributed to the editor and demoted/collapsed
    downstream, instead of the Hegel-attributed chapter bodies around them.
    Before #534 this material was dropped outright."""
    text = (
        "EDITORIAL INTRODUCTION\n\n"
        "para of editor's intro that must not be attributed to Hegel\n\n"
        "more editor commentary\n\n"
        "CHAPTER ONE\n\n"
        "real chapter body, attributed to Hegel\n\n"
        "GLOSSARY\n\n"
        "abbreviation: meaning\n\n"
        "another glossary entry\n\n"
        "CHAPTER TWO\n\n"
        "second real chapter body\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    sections = [c.section for c in chunks]
    editorial = [c for c in chunks if c.block_type == "editorial"]
    non_editorial = [c for c in chunks if c.block_type is None]
    assert "Chapter One, ¶1" in sections
    assert "Chapter Two, ¶1" in sections
    # The editorial bodies survive, tagged, not attributed to Hegel.
    assert any("editor" in c.text.lower() for c in editorial)
    assert any("glossary" in c.text.lower() for c in editorial)
    assert any("abbreviation: meaning" in c.text for c in editorial)
    # The real chapter bodies are untagged and untouched.
    assert not any("editor" in c.text.lower() for c in non_editorial)
    assert not any("glossary" in c.text.lower() for c in non_editorial)
    assert any("real chapter body" in c.text for c in non_editorial)
    assert any("second real chapter body" in c.text for c in non_editorial)


def test_split_by_chapter_tags_ocr_garbled_editorial_headings(tmp_path: Path):
    """OCR mangles "Editorial Introduction" into many letter-spaced forms;
    the editorial filter normalizes them away before matching, and the
    matched body is kept but tagged `block_type='editorial'`."""
    text = "EDITORIAL INTR O DUCTION\n\neditor's commentary text\n\nCHAPTER ONE\n\nHegel body\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    assert any(c.block_type == "editorial" and "editor" in c.text.lower() for c in chunks)
    assert any(c.section == "Chapter One, ¶1" and c.block_type is None for c in chunks)


def test_split_by_chapter_drops_bibliography_blurb_bodies(tmp_path: Path):
    """A sub-heading like "A. General Works" or "II. Studies" looks like a
    normal chapter to the splitter, so editorial-heading filtering can't
    catch it. The content-based filter recognises the body's bibliographic
    shape (repeated `SURNAME, FIRSTNAME. Title. City, Year.`) and drops
    it before emit."""
    text = (
        "A. GENERAL WORKS\n\n"
        "CAIRD, EDWARD. Hegel. Philadelphia, 1883. Concise and clear, "
        "confined to an outline. CROCE, BENEDETTO. What Is Living and What "
        "Is Dead in the Philosophy of Hegel. London, 1925. A forceful "
        "statement. MURE, G. R. G. An Introduction to Hegel. Oxford, 1940.\n\n"
        "CHAPTER ONE\n\n"
        "real Hegel paragraph here\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    bodies = [c.text for c in chunks]
    assert not any("CAIRD" in b for b in bodies)
    assert not any("CROCE" in b for b in bodies)
    assert any("real Hegel paragraph" in b for b in bodies)


def test_split_by_chapter_honors_per_work_skip_headings(tmp_path: Path):
    """`CorpusWork.skip_headings` tags a specific edition's translator/editor
    preface `block_type='editorial'` rather than attributing it to Hegel,
    for a heading the global filter intentionally keeps (Hegel writes his
    own prefaces in PhG, PR, etc., so "Preface" can't be globally banned).
    Before #534 the matched body was dropped outright."""
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x",
        title="Test CorpusWork",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="chapter",
        skip_headings=("Preface",),
    )
    text = (
        "PREFACE\n\n"
        "editor preface body — must not be attributed to Hegel\n\n"
        "CHAPTER ONE\n\n"
        "real Hegel paragraph\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, work, tmp_path / "x.pdf"))
    editorial = [c for c in chunks if c.block_type == "editorial"]
    non_editorial = [c for c in chunks if c.block_type is None]
    assert any("editor preface" in c.text for c in editorial)
    assert not any("editor preface" in c.text for c in non_editorial)
    assert any("real Hegel paragraph" in c.text for c in non_editorial)


def test_split_by_chapter_skip_headings_default_keeps_preface(tmp_path: Path):
    """Without `skip_headings`, a "Preface" chapter is preserved — Hegel
    has plenty of his own, and this is the safety net for the per-work
    opt-in design."""
    text = "PREFACE\n\nHegel's own preface body\n\nCHAPTER ONE\n\nmain chapter body\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    assert any("Hegel's own preface body" in c.text for c in chunks)


def test_page_furniture_is_separated_for_works_that_opt_in(tmp_path):
    text = (
        "CHAPTER ONE\n\n"
        "THE LECTURES OF 1822-3 Caesar's Commentaries, belong here too.4 "
        "In particular. 4. On Herodotus, see the Fragment. 135\n"
    )
    # `_make_work` does not take `page_furniture`; build the work directly.
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="lwh",
        title="Lectures",
        translator="T",
        edition_year="2011",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="chapter",
        page_furniture=True,
    )
    chunks = list(corpus_parse.split_by_chapter(text, work, tmp_path / "x.pdf"))

    body = [c for c in chunks if c.block_type is None]
    notes = [c for c in chunks if c.block_type == "note"]
    assert len(body) == 1
    assert len(notes) == 1
    assert body[0].text == "Caesar's Commentaries, belong here too.4 In particular."
    assert notes[0].text == "4. On Herodotus, see the Fragment."
    # Sibling numbering, NOT a renumbered ¶ — `section` feeds `chunk_id`, so
    # renumbering would churn every chunk after the insertion.
    assert notes[0].section.endswith(".note")


def test_page_furniture_strips_running_head_with_no_trailing_notes(tmp_path: Path):
    """Most pages carry a running head but end mid-paragraph with no note
    block at all — the common case, and the one that exercises the
    `if note_text:` branch's False side inside the opt-in pass."""
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="lwh",
        title="Lectures",
        translator="T",
        edition_year="2011",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="chapter",
        page_furniture=True,
    )
    text = "CHAPTER ONE\n\nTHE LECTURES OF 1822-3 Ordinary prose with no note block.\n"
    chunks = list(corpus_parse.split_by_chapter(text, work, tmp_path / "x.pdf"))
    notes = [c for c in chunks if c.block_type == "note"]
    body = [c for c in chunks if c.block_type is None]
    assert notes == []
    assert len(body) == 1
    assert body[0].text == "Ordinary prose with no note block."


def test_page_furniture_note_split_preserves_editorial_block_type(tmp_path: Path):
    """A footnote split out of an editorial chunk must itself stay
    `block_type='editorial'`, or the Reader's `groupEditorialRuns` sees
    editorial/note/editorial and fragments one disclosure into several
    (#533 review finding 1). A note split from a non-editorial chunk
    still gets plain `block_type='note'`."""
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="lwh",
        title="Lectures",
        translator="T",
        edition_year="2011",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="chapter",
        page_furniture=True,
    )
    text = (
        "EDITORIAL INTRODUCTION\n\n"
        "THE LECTURES OF 1822-3 Caesar's Commentaries, belong here too.4 "
        "In particular. 4. On Herodotus, see the Fragment. 135\n\n"
        "CHAPTER ONE\n\n"
        "THE LECTURES OF 1822-3 Caesar's Commentaries, belong here too.4 "
        "In particular. 4. On Herodotus, see the Fragment. 135\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, work, tmp_path / "x.pdf"))

    editorial = [c for c in chunks if c.block_type == "editorial"]
    notes = [c for c in chunks if c.block_type == "note"]
    body = [c for c in chunks if c.block_type is None]

    # Editorial intro's body AND its split-out footnote are both editorial.
    assert len(editorial) == 2
    assert any("Caesar's Commentaries" in c.text for c in editorial)
    assert any("On Herodotus" in c.text for c in editorial)

    # Chapter One's parent block_type is None, so its footnote still gets
    # plain "note", not "editorial".
    assert len(body) == 1
    assert "Caesar's Commentaries" in body[0].text
    assert len(notes) == 1
    assert "On Herodotus" in notes[0].text


def test_split_by_chapter_ignores_page_furniture_when_not_opted_in(tmp_path: Path):
    """The `page_furniture=False` default (guarding the opt-in) must leave
    running heads, trailing notes, and page numbers untouched."""
    text = (
        "CHAPTER ONE\n\n"
        "THE LECTURES OF 1822-3 Caesar's Commentaries, belong here too.4 "
        "In particular. 4. On Herodotus, see the Fragment. 135\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    notes = [c for c in chunks if c.block_type == "note"]
    assert notes == []
    assert any("THE LECTURES OF 1822-3" in c.text for c in chunks)
    assert any(c.text.rstrip().endswith("135") for c in chunks)


def test_bibliographical_note_heading_is_treated_as_editorial(tmp_path: Path):
    """Variants of "Bibliographical Note" must be classified editorial —
    the older list only matched `bibliography`, which isn't a substring of
    `bibliographical`. (Classification only: since #534 a matched heading's
    body is tagged `block_type='editorial'`, not dropped.)"""
    assert corpus_parse._is_editorial_heading("Bibliographical Note") is True
    assert (
        corpus_parse._is_editorial_heading("Bibliographical Note II. Some Books About Hegel")
        is True
    )
    assert corpus_parse._is_editorial_heading("Further Reading") is True
    assert corpus_parse._is_editorial_heading("Selected Bibliography") is True
    assert corpus_parse._is_editorial_heading("In Memoriam Henry Silton Harris") is True


def test_split_by_chapter_falls_back_to_paragraph_only_when_no_headings(tmp_path: Path):
    text = "para one\n\npara two\n\npara three"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["¶1", "¶2", "¶3"]


def test_split_by_chapter_merges_wrapped_heading_continuations(tmp_path: Path):
    """A long ALL-CAPS heading that PDF extraction wraps onto multiple lines
    should arrive at the chunker as a single label."""
    text = (
        "front matter\n\n"
        "FIRST HEADING WHICH WRAPS ACROSS\n"
        "TWO PRINTED LINES\n\n"
        "para of chapter one\n\n"
        "SECOND CHAPTER\n\n"
        "para of chapter two\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))
    sections = [c.section for c in chunks]
    # The wrapped heading is treated as one label, not two separate ones.
    assert "First Heading Which Wraps Across Two Printed Lines, ¶1" in sections
    assert "Second Chapter, ¶1" in sections
    # No fragment-as-its-own-heading.
    assert not any(s == "Two Printed Lines, ¶1" for s in sections if "First" not in s)


# Cicero's Loeb translations open each traditional chapter with its numeral
# run into the first sentence (#731). The fixture keeps that shape: a book
# head, then numbered chapters whose first line is prose that wraps.
_NUMBERED_CHAPTERS = (
    "BOOK I\n\n"
    "MORAL GOODNESS\n\n"
    "My dear son Marcus, you have now been studying a full year.\n\n"
    "XII. This also I observe--that he who would properly have been called\n"
    "a perduellis, was called a hostis.\n\n"
    "And this is the second paragraph of the twelfth chapter.\n\n"
    "XIII. Again, we must keep faith even with an enemy, as Regulus\n"
    "did when he was taken prisoner.\n\n"
    "BOOK II\n\n"
    "EXPEDIENCY\n\n"
    "XII. Let it be set down as an established principle, then, that\n"
    "what is morally wrong is never expedient.\n"
)


def test_split_by_chapter_numbered_sentence_keeps_its_text(tmp_path: Path):
    """The sentence a chapter numeral runs into is body text, not a label.
    Taking it as the label deleted it from the index (#731)."""

    chunks = list(
        corpus_parse.split_by_chapter(_NUMBERED_CHAPTERS, _make_work("chapter"), tmp_path / "x.txt")
    )
    text = " ".join(c.text for c in chunks)
    assert "This also I observe--that he who would properly have been called" in text
    assert "Again, we must keep faith even with an enemy" in text
    assert "Let it be set down as an established principle" in text
    assert not any("observe" in (c.section or "") for c in chunks)


def test_split_by_chapter_numbered_sentence_labels_by_numeral_under_its_book(tmp_path: Path):
    """The numeral stays a chapter boundary, labelled under the book it sits
    in so Book I's XII and Book II's XII do not collide."""

    chunks = list(
        corpus_parse.split_by_chapter(_NUMBERED_CHAPTERS, _make_work("chapter"), tmp_path / "x.txt")
    )
    sections = [c.section for c in chunks]
    assert sections == [
        "Book I Moral Goodness, ¶1",
        "Book I Moral Goodness, XII, ¶1",
        "Book I Moral Goodness, XII, ¶2",
        "Book I Moral Goodness, XIII, ¶1",
        "Book II Expediency, XII, ¶1",
    ]
    assert chunks[1].text.startswith("This also I observe")


def test_split_by_chapter_keeps_roman_titles_whole(tmp_path: Path):
    """A roman numeral followed by a title, alone on its line, is still one
    heading — the Inwood shape the branch was written for."""

    text = (
        "I. Sensory Certainty: The This and Meaning\n\n"
        "The knowledge which is at the start our object.\n\n"
        "II. Perception\n\n"
        "Immediate certainty does not take over the truth.\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.section for c in chunks] == [
        "I. Sensory Certainty: The This and Meaning, ¶1",
        "II. Perception, ¶1",
    ]


def test_split_by_chapter_index_is_an_editorial_heading(tmp_path: Path):
    """`INDEX` is five letters, under the all-caps branch's seven, so Hume's
    index was indexed as the last chapter's body (#731)."""

    text = (
        "SECTION XII. OF THE ACADEMICAL PHILOSOPHY\n\n"
        "Commit it then to the flames.\n\n"
        "INDEX\n\n"
        "Abstraction, 155.\n\n"
        "Academics, 41.\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    by_text = {c.text: c for c in chunks}
    assert by_text["Commit it then to the flames."].block_type is None
    assert by_text["Abstraction, 155."].block_type == "editorial"
    assert by_text["Abstraction, 155."].section == "Index, ¶1"


def test_split_by_chapter_contents_index_does_not_swallow_the_next_heading(tmp_path: Path):
    """A contents page lists `INDEX` last, right above the first section
    head. Merging the two typed Section I as editorial."""

    text = (
        "CONTENTS\n\n"
        "INDEX\n\n"
        "SECTION I. OF THE DIFFERENT SPECIES OF PHILOSOPHY\n\n"
        "Moral philosophy may be treated after two different manners.\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    body = next(c for c in chunks if c.text.startswith("Moral philosophy"))
    assert body.block_type is None
    assert body.section.startswith("Section I. of the Different Species")


def test_split_by_chapter_reads_french_livre_and_chapitre_heads(tmp_path: Path):
    """`LIVRE CINQUIÈME` has an accented capital and `CHAPITRE I er` an
    ordinal suffix; neither matched the ASCII-only branches (#793)."""

    text = (
        "LIVRE CINQUIÈME.\n\n"
        "CHAPITRE I er .\n\n"
        "Les Sémites blancs dans l'Asie antérieure.\n\n"
        "CHAPITRE II.\n\n"
        "Les Sémites noirs.\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.section for c in chunks] == [
        "Livre Cinquième. Chapitre I, ¶1",
        "Chapitre II, ¶1",
    ]


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("I. Sensory Certainty: The This and Meaning", True),
        ("II. Perception", True),
        ("INDEX", True),
        ("LIVRE CINQUIÈME.", True),
        ("CHAPITRE I er .", True),
        # Numbered sentences: a reflowed line must stay in its paragraph.
        ("IV. Thoars , & autre André, Vicomte de", False),
        ("XII. This also I observe--that he who would properly have been called", False),
        ("I. Elle ordonne que les mesures de grains seront égales", False),
    ],
)
def test_is_heading_line(line: str, expected: bool):
    assert split_paragraphic.is_heading_line(line) is expected


def test_merge_continuation_headings_caps_at_four_lines():
    import re as _re

    # Use multi-letter tokens that aren't Roman numerals so neither the
    # letter-space sanitizer nor the title-case Roman preservation perturbs
    # the synthetic merged label — we're exercising the cap, not cleanup.
    text = "AAA\nBBB\nFOO\nBAR\nQUX\nZZZ\n"
    matches = list(_re.finditer(r"(?m)^([A-Z]{3})$", text))
    merged = corpus_parse._merge_continuation_headings(text, matches)
    # Cap is 4: first chunk is 5 lines (the start + 4 merge attempts), then ZZZ separate.
    assert len(merged) == 2
    assert merged[0][2] == "Aaa Bbb Foo Bar Qux"
    assert merged[1][2] == "Zzz"


def test_merge_continuation_headings_skips_duplicate_text():
    """zeno.org sometimes prints a chapter title twice in adjacent positions
    (breadcrumb + heading). The merge logic should skip the duplicate so we
    don't produce "Foo Foo"-shaped labels."""
    import re as _re

    text = "VIII. Das absolute Wissen\nVIII. Das absolute Wissen\nreal chapter body\n"
    matches = list(_re.finditer(r"(?m)^([IVX]+\.[^\n]+)$", text))
    merged = corpus_parse._merge_continuation_headings(text, matches)
    assert len(merged) == 1
    assert merged[0][2] == "VIII. Das absolute Wissen"


# ---------- emit / chunk shape ----------


def test_emit_returns_none_for_empty_text(tmp_path: Path):
    work = _make_work("section")
    assert corpus_parse._emit(work, tmp_path / "x.pdf", "§1", "   \n  \n") is None


def test_emit_populates_corpus_author_translator(tmp_path: Path):
    work = _make_work("section")
    chunk = corpus_parse._emit(work, tmp_path / "x.pdf", "§1", "real text")
    assert chunk is not None
    assert chunk.corpus == "hegel"
    assert chunk.author == "Hegel"
    assert chunk.lang == "eng"
    assert chunk.translator == "T"
    assert chunk.edition_year == "2000"
    assert chunk.work == "Test CorpusWork"


def test_emit_chunk_id_is_stable(tmp_path: Path):
    work = _make_work("section")
    a = corpus_parse._emit(work, tmp_path / "x.pdf", "§1", "same body text")
    b = corpus_parse._emit(work, tmp_path / "x.pdf", "§1", "same body text")
    assert a is not None
    assert b is not None
    assert a.chunk_id == b.chunk_id


def test_emit_propagates_work_lang_to_chunk(tmp_path: Path):
    """German originals declare lang='deu'; emitted chunks must carry it."""
    work_de = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x_de",
        title="Test",
        translator="(Original)",
        edition_year="1820",
        filenames=("x.html",),
        fmt="html",
        locator="section",
        lang="deu",
    )
    chunk = corpus_parse._emit(work_de, tmp_path / "x.html", "§1", "body")
    assert chunk is not None
    assert chunk.lang == "deu"
    # English work entries (default) still come out as 'en'.
    work_en = _make_work("section")
    en_chunk = corpus_parse._emit(work_en, tmp_path / "x.pdf", "§1", "body")
    assert en_chunk is not None
    assert en_chunk.lang == "eng"


def test_emit_chunk_id_changes_when_lang_changes(tmp_path: Path):
    """Same text in two languages must produce distinct chunk_ids — otherwise
    a German §1 would silently overwrite the English §1 in the store."""
    work_en = _make_work("section")
    work_de = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x_de",
        title="Test CorpusWork",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="section",
        lang="deu",
    )
    a = corpus_parse._emit(work_en, tmp_path / "x.pdf", "§1", "body")
    b = corpus_parse._emit(work_de, tmp_path / "x.pdf", "§1", "body")
    assert a is not None
    assert b is not None
    assert a.chunk_id != b.chunk_id


def test_extract_html_reads_text_and_strips_nav_chrome(tmp_path: Path):
    """`extract_html` should drop nav / footer / mw-editsection elements and
    keep the .mw-parser-output (or whole body) text."""
    sample = """<!doctype html>
<html><head><title>x</title></head><body>
<nav class="navigation-not-searchable">junk nav</nav>
<div class="mw-parser-output">
  <h2>Heading</h2>
  <p>real body text here.</p>
  <span class="mw-editsection">[edit]</span>
  <p>second paragraph.</p>
</div>
<footer>page footer</footer>
</body></html>
"""
    p = tmp_path / "sample.html"
    p.write_text(sample, encoding="utf-8")
    text = corpus_parse.extract_html(p)
    assert "real body text here" in text
    assert "second paragraph" in text
    assert "junk nav" not in text
    assert "page footer" not in text
    assert "[edit]" not in text


def test_extract_html_handles_zeno_org_layout(tmp_path: Path):
    """zeno.org uses `#zenoCOText` for body and `.zenoCOHeader`, etc. for
    chrome. Concatenated dumps produced by the German downloader have many
    `#zenoCOText` blocks separated by site chrome."""
    sample = """<!doctype html>
<html><body>
<div class="zenoSF">search box</div>
<div id="zenoTF">top frame</div>
<div class="zenoCOHeader">chapter heading chrome</div>
<div class="zenoCOHeadline">site headline chrome</div>
<div id="zenoCOText">
  <p>first chapter body fragment.</p>
</div>
<div class="zenoCOFooterLine">previous / next nav</div>
<div class="adsbygoogle">advertising</div>
<div id="zenoCOText">
  <p>second chapter body fragment.</p>
</div>
</body></html>
"""
    p = tmp_path / "zeno.html"
    p.write_text(sample, encoding="utf-8")
    text = corpus_parse.extract_html(p)
    assert "first chapter body fragment" in text
    assert "second chapter body fragment" in text
    assert "search box" not in text
    assert "top frame" not in text
    assert "chapter heading chrome" not in text
    assert "previous / next nav" not in text
    assert "advertising" not in text


def test_german_works_have_lang_de():
    """All four major German entries in hegel_works should declare lang='deu'."""
    codes = {"phg_de", "pr_de", "enz_de", "sol_de"}
    found = {w.code for w in hegel_works.WORKS if w.lang == "deu"}
    assert codes <= found, f"missing German lang on: {codes - found}"


def test_derive_zeno_heading_strips_root_and_decodes():
    """URL paths → readable chapter labels."""
    root = "/Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Ph%C3%A4nomenologie+des+Geistes"
    h = corpus_parse._derive_zeno_heading(
        root + "/A.+Bewu%C3%9Ftsein/I.+Die+sinnliche+Gewi%C3%9Fheit",
        root,
    )
    assert h == "A. Bewußtsein › I. Die sinnliche Gewißheit"
    # Root → empty heading
    assert corpus_parse._derive_zeno_heading(root, root) == ""


def test_split_zeno_pages_emits_clean_chapter_labels(tmp_path: Path):
    """Each ZENO_PAGE marker should produce a chunk-block whose `book`
    field is the chapter path tail, with paragraphs split inside."""
    html = (
        "<!-- ZENO_PAGE: /Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Test+Werk -->\n"
        '<div id="zenoCOText">root landing — drop me\n\nor keep, doesn\'t matter</div>\n\n'
        "<!-- ZENO_PAGE: /Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Test+Werk/Vorrede -->\n"
        '<div id="zenoCOText"><p>preface paragraph one.</p><p>preface paragraph two.</p></div>\n\n'
        "<!-- ZENO_PAGE: /Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Test+Werk/A.+Bewu%C3%9Ftsein -->\n"
        '<div id="zenoCOText"><p>chapter A body paragraph.</p></div>\n'
    )
    p = tmp_path / "test.html"
    p.write_text(html, encoding="utf-8")
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="t_de",
        title="Test Werk",
        translator="(Original)",
        edition_year="1820",
        filenames=("test.html",),
        fmt="html",
        locator="chapter",
        lang="deu",
    )
    chunks = list(corpus_parse.split_zeno_pages(html, work, p))
    # Ensure proper umlaut decoding in headings.
    headings = {c.book for c in chunks if c.book}
    assert "Vorrede" in headings
    assert "A. Bewußtsein" in headings
    assert all(c.lang == "deu" for c in chunks)
    # Chapter sections look like "<heading>, ¶<idx>" or "¶<idx>" (root).
    sections = [c.section for c in chunks]
    assert any(s.startswith("Vorrede,") for s in sections)
    assert any(s.startswith("A. Bewußtsein,") for s in sections)


def test_split_zeno_pages_types_briefe_valedictions_as_signature(tmp_path: Path):
    # #291: Briefe's raw source is a zeno.org dump (ZENO_PAGE markers), so
    # it goes through split_zeno_pages, not split_by_chapter — a letter
    # closing ending "... Friedrich Nietzsche" is his own words, not
    # editorial apparatus, but is structurally a valediction and must be
    # typed so retrieval caps it like one.
    html = (
        "<!-- ZENO_PAGE: /Philosophie/M/Nietzsche,+Friedrich/Briefe -->\n"
        '<div id="zenoCOText">root landing — drop me</div>\n\n'
        "<!-- ZENO_PAGE: /Philosophie/M/Nietzsche,+Friedrich/Briefe/An+Carl+von+Gersdorff -->\n"
        '<div id="zenoCOText">'
        "<p>Lieber Freund, ich danke Dir herzlich für Deinen Brief und die Nachricht, "
        "die er brachte, hat mich sehr gefreut.</p>"
        "<p>Mit den herzlichsten Wünschen allezeit der Ihrige Friedrich Nietzsche</p>"
        "</div>\n"
    )
    p = tmp_path / "briefe.html"
    p.write_text(html, encoding="utf-8")
    work = corpus_works.CorpusWork(
        code="briefe",
        title="Briefe",
        translator="(Original)",
        edition_year="1858-1889",
        filenames=("briefe.html",),
        fmt="html",
        locator="chapter",
        lang="deu",
        corpus="nietzsche",
        author="Nietzsche",
    )
    chunks = list(corpus_parse.split_zeno_pages(html, work, p))
    by_text = {c.text: c.block_type for c in chunks}
    assert (
        by_text["Mit den herzlichsten Wünschen allezeit der Ihrige Friedrich Nietzsche"]
        == "signature"
    )
    assert all(bt is None for text_, bt in by_text.items() if "Friedrich Nietzsche" not in text_)


def test_split_zeno_pages_does_not_type_signature_for_other_works(tmp_path: Path):
    # The gate is the Briefe work code, not the phrase alone — an
    # unrelated work whose text happens to end in the same words is left
    # untouched.
    html = (
        "<!-- ZENO_PAGE: /Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Test+Werk -->\n"
        '<div id="zenoCOText">root landing — drop me</div>\n\n'
        "<!-- ZENO_PAGE: /Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Test+Werk/A -->\n"
        '<div id="zenoCOText"><p>This body ends with the words Friedrich Nietzsche for testing.</p></div>\n'
    )
    p = tmp_path / "test.html"
    p.write_text(html, encoding="utf-8")
    chunks = list(corpus_parse.split_zeno_pages(html, _make_work("chapter"), p))
    assert all(c.block_type is None for c in chunks)


def test_split_zeno_pages_returns_nothing_when_no_markers(tmp_path: Path):
    chunks = list(
        corpus_parse.split_zeno_pages(
            "<p>plain html no markers</p>", _make_work("chapter"), tmp_path / "x.html"
        )
    )
    assert chunks == []


def test_kant_works_table_declares_kant_corpus_and_author():
    """Kant entries must override the HegelWork defaults so chunks land in
    the Kant corpus rather than getting silently filed under Hegel."""
    from minerva.authors import kant_works

    assert len(kant_works.WORKS) >= 10
    for w in kant_works.WORKS:
        assert w.corpus == "kant", f"{w.code!r} corpus={w.corpus!r}"
        assert w.author == "Kant", f"{w.code!r} author={w.author!r}"
        # The German originals are 'deu'; the Cambridge English Critique
        # PDFs (krv_en, kpv_en, ku_en) are 'eng'. Both are valid.
        assert w.lang in ("deu", "eng"), f"{w.code!r} lang={w.lang!r}"


def test_kant_works_has_english_critique_entries():
    """The three Critiques plus the Gregor omnibus's constituent
    works must be wired up. KrV and KU have their own standalone
    PDFs; KpV and the rest live inside `practical_philosophy_gregor.pdf`
    as page ranges (see kant_works.py for the full bookmark map)."""
    from minerva.authors import kant_works

    en_codes = {w.code for w in kant_works.WORKS if w.lang == "eng"}
    # Standalone Critique PDFs. Each has its own pages range to trim
    # publisher / editor front matter from the start and back-matter
    # apparatus (Editorial Notes, Glossary, Index) from the end.
    for code in ("krv_en", "ku_en"):
        assert code in en_codes
        w = next(x for x in kant_works.WORKS if x.code == code)
        assert w.fmt == "pdf"
        assert w.filenames == (f"{code}.pdf",)
        assert w.pages is not None
        assert w.pages[1] >= w.pages[0]
    # Gregor omnibus entries share one filename and each declares a
    # `pages` range.
    omnibus_codes = {
        "schulz_review_en",
        "aufklaerung_en",
        "book_publication_en",
        "gms_en",
        "hufeland_review_en",
        "ulrich_review_en",
        "kpv_en",
        "theory_practice_en",
        "perpetual_peace_en",
        "metaphysics_morals_en",
        "right_to_lie_en",
        "turning_out_books_en",
    }
    assert omnibus_codes <= en_codes
    for code in omnibus_codes:
        w = next(x for x in kant_works.WORKS if x.code == code)
        assert w.filenames == ("practical_philosophy_gregor.pdf",)
        assert w.pages is not None
        assert w.pages[1] >= w.pages[0]


def test_kant_find_works_returns_all_matches_for_omnibus():
    """The Gregor PDF is claimed by 12 Works; find_works must return
    all of them (find_work returns only the first, for legacy callers)."""
    from minerva.authors import kant_works

    matches = kant_works.find_works("practical_philosophy_gregor.pdf")
    assert len(matches) == 12
    # Each one has a pages range, and ranges don't overlap.
    ranges = sorted((w.pages[0], w.pages[1], w.code) for w in matches)
    from itertools import pairwise

    for (_a_start, a_end, a_code), (b_start, _b_end, b_code) in pairwise(ranges):
        assert a_end < b_start, f"overlap between {a_code} and {b_code}"


def test_kant_find_work_resolves_canonical_filenames():
    from minerva.authors import kant_works

    krv = kant_works.find_work("krv_de.html")
    assert krv is not None
    assert krv.code == "krv_de"
    assert krv.title == "Kritik der reinen Vernunft"


def test_emit_uses_work_corpus_and_author(tmp_path: Path):
    """Generalized HegelWork should produce chunks with the work's own
    corpus/author, not the Hegel hardcoded defaults."""
    from minerva.authors import kant_works

    krv = kant_works.WORKS[0]
    chunk = corpus_parse._emit(krv, tmp_path / "krv.html", "Vorrede, ¶1", "body")
    assert chunk is not None
    assert chunk.corpus == "kant"
    assert chunk.author == "Kant"
    assert chunk.work == "Kritik der reinen Vernunft"
    assert chunk.lang == "deu"


# ---------- find_work dispatch ----------


def test_find_work_matches_canonical_filename():
    w = hegel_works.find_work("phenomenology_of_spirit_inwood.pdf")
    assert w is not None
    assert w.code == "phg"
    assert w.translator == "Inwood"


def test_phg_inwood_and_pinkard_are_distinct_works():
    inwood = hegel_works.find_work(
        "georg-wilhelm-friedrich-hegel-the-phenomenology-of-spirit-translated-by-michael-inwood.pdf"
    )
    pinkard = hegel_works.find_work(
        "g-w-f-hegel-the-phenomenology-of-spirit-translated-by-terry-pinkard-1.pdf"
    )
    assert inwood is not None
    assert pinkard is not None
    assert inwood.code == "phg"
    assert pinkard.code == "phg_pinkard"
    assert inwood.title != pinkard.title  # surface-disambiguated in citations
    assert inwood.translator == "Inwood"
    assert pinkard.translator == "Pinkard"


def test_find_work_is_case_insensitive():
    w = hegel_works.find_work(
        "ELEMENTS OF THE PHILOSOPHY OF RIGHT (CAM - GEORG WILHELM FRIEDRICH HEGEL.EPUB"
    )
    assert w is not None
    assert w.code == "pr"


def test_find_work_returns_none_for_unknown_file():
    assert hegel_works.find_work("totally_unrelated.pdf") is None


def test_find_work_supports_alias_filenames():
    # `enz_logic` declares multiple candidate filenames so the user can rename freely.
    aliased = hegel_works.find_work("encyclopedia_of_the_philosophical_sciences.pdf")
    assert aliased is not None
    assert aliased.code == "enz_logic"


def test_enz_parts_have_distinct_max_sections():
    """Encyclopedia Logic ends at §244; Philosophy of Mind runs §377-577."""
    logic = hegel_works.find_work("encyclopedia_of_the_philosophical_sciences.pdf")
    mind = hegel_works.find_work("g-w-f-hegel-philosophy-of-mind-1.pdf")
    assert logic is not None
    assert mind is not None
    assert logic.code == "enz_logic"
    assert mind.code == "enz_mind"
    assert logic.max_section == 244
    assert mind.max_section == 577


# ---------- parse_dir dispatch ----------


def test_parse_dir_skips_unknown_files(tmp_path: Path, capsys):
    # An unknown file should be skipped with a warning, not crash the iterator.
    (tmp_path / "totally_unknown.pdf").write_bytes(b"%PDF-1.4\n%%EOF\n")
    chunks = list(corpus_parse.parse_dir(tmp_path, hegel_works.find_work, label="hegel"))
    assert chunks == []
    captured = capsys.readouterr()
    assert "skipping unknown file" in captured.out


def _multiwork_fixtures() -> tuple[corpus_works.CorpusWork, corpus_works.CorpusWork]:
    def mk(code: str, title: str) -> corpus_works.CorpusWork:
        return corpus_works.CorpusWork(
            code=code,
            title=title,
            translator="Tester",
            edition_year="2026",
            filenames=("omnibus.txt",),
            fmt="txt",
            locator="chapter",
            corpus="kant",
            author="Kant",
        )

    return mk("first", "First Treatise"), mk("second", "Second Treatise")


def test_parse_dir_dispatches_all_works_claiming_a_file(tmp_path: Path):
    """Regression: multi-work files must produce chunks for EVERY claiming
    work. The old reflective `find_works` discovery keyed off
    `find_work.__module__`, which is `minerva.corpus_works` for every
    `make_find_work` closure — so it never fired and 11 of the 12 Gregor
    omnibus Kant works were silently skipped."""
    first, second = _multiwork_fixtures()
    works = (first, second)
    (tmp_path / "omnibus.txt").write_text(
        "A reasonably substantial paragraph of invented prose, long enough "
        "that the paragraph splitter keeps it as a real body chunk rather "
        "than discarding it as front-matter noise or a stray heading line.\n",
        encoding="utf-8",
    )
    find_work = corpus_works.make_find_work(works)

    def find_works(filename: str) -> list[corpus_works.CorpusWork]:
        return [w for w in works if filename in w.filenames]

    chunks = list(corpus_parse.parse_dir(tmp_path, find_work, label="kant", find_works=find_works))
    titles = {c.work for c in chunks}
    assert titles == {"First Treatise", "Second Treatise"}


def test_registry_corpus_label_passes_find_works_to_parse_dir(monkeypatch, tmp_path: Path):
    """The ingest registry must hand the author module's `find_works` to
    `corpus.parse_dir` explicitly — reflective discovery cannot work."""
    from minerva.authors import kant_works
    from minerva.ingest import registry as ingest_registry

    captured: dict[str, object] = {}

    def fake_parse_dir(directory, find_work, *, label, find_works=None):
        captured["find_work"] = find_work
        captured["find_works"] = find_works
        return iter(())

    monkeypatch.setattr(corpus_parse, "parse_dir", fake_parse_dir)
    parse = ingest_registry._corpus_label("kant", "kant_works")
    list(parse(tmp_path))
    assert captured["find_work"] is kant_works.find_work
    assert captured["find_works"] is kant_works.find_works


# ---------- letter-free chunk filter ----------


def test_emit_drops_letter_free_paragraphs(tmp_path: Path):
    """Aphorism-number lines, bare section markers, separators, and OCR
    glyph soup must not become chunks (they were ~6,500 strong before
    the 2026-06-10 cleanup round)."""
    work = _make_work("chapter")
    for junk in ("1", "2.", "§ 9", "----", "■", "• •", "[129]", "+20"):
        assert corpus_parse._emit(work, tmp_path / "x.pdf", "¶1", junk) is None, junk


def test_emit_keeps_short_but_real_text(tmp_path: Path):
    work = _make_work("chapter")
    for real in ("Ha!", "Eis", "ὁ", "von", "Über"):
        chunk = corpus_parse._emit(work, tmp_path / "x.pdf", "¶1", real)
        assert chunk is not None, real


def test_dropping_junk_paragraph_does_not_renumber_survivors(tmp_path: Path):
    """¶ indices are assigned before the filter, so removing a junk
    paragraph must not change the section labels — and therefore the
    content-hashed chunk_ids — of the surviving paragraphs."""
    work = _make_work("chapter")
    body_a = "A real paragraph of invented prose that is long enough to keep."
    body_b = "Another real paragraph of invented prose that also survives."

    chunks = list(
        corpus_parse._split_chapter_block(
            work, tmp_path / "x.pdf", "Vorrede", f"1\n\n{body_a}\n\n2\n\n{body_b}"
        )
    )
    # The junk lines still consume ¶1 and ¶3 — survivors keep the same
    # ¶ index (and so the same content-hashed chunk_id) they had before
    # the filter existed.
    assert [c.section for c in chunks] == ["Vorrede, ¶2", "Vorrede, ¶4"]
    assert [c.text for c in chunks] == [body_a, body_b]


# ---------- oversized paragraphs (#176) ----------

# Jones's 1776 Brutus runs Cicero's dialogue continuously: 251,812 characters
# across 66 blank-line breaks, so one "paragraph" reaches 33,241 chars while
# the same file's Orator half (205 breaks in 206,726 chars) is fine. Opt-in
# per work, because the same splitter serves Hegel's §244, which #385 says
# must NOT be split into ten index chunks.


def _capped_work(cap: int) -> corpus_works.CorpusWork:
    return corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x",
        title="Test CorpusWork",
        translator="T",
        edition_year="2000",
        filenames=("x.txt",),
        fmt="txt",
        locator="chapter",
        max_paragraph_chars=cap,
    )


def _turn(speaker_line: str, filler: int) -> str:
    return f'"{speaker_line} {"word " * filler}end."--'


def test_an_oversized_paragraph_splits_at_speech_turns(tmp_path: Path):
    para = _turn("Upon my word, cried Atticus,", 60) + _turn("As I have been speaking,", 60)
    text = f"CHAPTER ONE\n\n{para}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _capped_work(400), tmp_path / "x.txt"))
    assert len(chunks) > 1
    assert all(len(c.text) <= 400 for c in chunks)


def test_split_pieces_carry_sub_locators_and_do_not_renumber_what_follows(tmp_path: Path):
    """`section` feeds `chunk_id`, so a split must not shift the paragraphs
    after it — that would churn every id downstream of the fix."""

    para = _turn("First speaker,", 60) + _turn("Second speaker,", 60)
    text = f"CHAPTER ONE\n\n{para}\n\nA short second paragraph.\n"
    chunks = list(corpus_parse.split_by_chapter(text, _capped_work(400), tmp_path / "x.txt"))
    sections = [c.section for c in chunks]
    assert sections[0] == "Chapter One, ¶1.1"
    assert sections[1] == "Chapter One, ¶1.2"
    assert sections[-1] == "Chapter One, ¶2"


def test_a_paragraph_within_budget_keeps_its_bare_locator(tmp_path: Path):
    """The churn guard: a paragraph under the cap is emitted exactly as
    before, so its chunk_id — which hashes `section` and `text[:120]` —
    does not move."""

    text = "CHAPTER ONE\n\nA paragraph that is comfortably within budget.\n"
    capped = list(corpus_parse.split_by_chapter(text, _capped_work(400), tmp_path / "x.txt"))
    plain = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.section for c in capped] == ["Chapter One, ¶1"]
    assert [c.chunk_id for c in capped] == [c.chunk_id for c in plain]


def test_a_work_without_a_cap_never_splits_a_paragraph(tmp_path: Path):
    """#385's pin. Hegel's §244 is 118,716 chars of which ~1,300 are Hegel;
    splitting it would yield ten index chunks instead of one, so works that
    have not opted in keep whole paragraphs however long."""

    para = _turn("First speaker,", 200) + _turn("Second speaker,", 200)
    text = f"CHAPTER ONE\n\n{para}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert len(chunks) == 1
    assert len(chunks[0].text) > 400


def test_an_oversized_paragraph_without_speech_turns_splits_at_sentences(tmp_path: Path):
    """Brutus is dialogue, but two of its ten oversized paragraphs carry no
    turn marker at all — a speech-only rule would leave those whole."""

    para = " ".join(f"Sentence number {i} runs on for a while here." for i in range(40))
    text = f"CHAPTER ONE\n\n{para}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _capped_work(400), tmp_path / "x.txt"))
    assert len(chunks) > 1
    assert all(len(c.text) <= 400 for c in chunks)


def test_no_text_is_lost_when_a_paragraph_splits(tmp_path: Path):
    para = _turn("First speaker,", 60) + _turn("Second speaker,", 60)
    text = f"CHAPTER ONE\n\n{para}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _capped_work(400), tmp_path / "x.txt"))
    squash = lambda s: "".join(s.split())  # noqa: E731 — whitespace-blind comparison
    assert squash("".join(c.text for c in chunks)) == squash(para)


def test_a_single_speech_turn_over_the_cap_splits_at_sentences(tmp_path: Path):
    """Turn boundaries alone leave one 9,070-char piece in the real Brutus:
    Cicero's longest uninterrupted answer is itself over the cap, so an
    oversized turn splits again at its sentence ends."""

    monologue = " ".join(f"Sentence number {i} runs on for a while here." for i in range(40))
    para = f'"{monologue}"--"A short reply."--'
    text = f"CHAPTER ONE\n\n{para}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _capped_work(400), tmp_path / "x.txt"))
    assert all(len(c.text) <= 400 for c in chunks), [len(c.text) for c in chunks]


# ---------- source chrome (#383, #298) ----------

# Two scrapers left their page furniture in the corpus: the Internet Archive's
# crawl-provenance block (33 chunks in Die deutsche Ideologie) and mlwerke.de's
# MEW edition note (18 chunks, 17 of them the whole chunk).

_IA_BLOCK = [
    "Organization: Internet Archive",
    "Collection: Wide Crawl Number 14 - Started Mar 4th, 2016 - Ended Sep 15th, 2016",
    "- Slash pages from every domain on the web:",
    "-- a list of domains using Survey crawl seeds",
    "-- a list of domains using Wide00012 web graph",
    "- Top ranked pages (up to a max of 100) from every linked-to domain using the "
    "Wide00012 inter-domain navigational link graph",
    "-- a ranking of all URLs that have more than one incoming inter-domain link "
    "(rank was determined by number of incoming links using Wide00012 inter domain links)",
    "-- up to a maximum of 100 most highly ranked URLs per domain",
]

_EDITION_NOTE = (
    "Seitenzahlen verweisen auf: Karl Marx - Friedrich Engels - Werke, Band 25, "
    '"Das Kapital", Bd. III, Sechster Abschnitt, S. 627 - 652 Dietz Verlag, Berlin/DDR 1983'
)


def test_internet_archive_crawl_lines_are_dropped(tmp_path: Path):
    body = "\n\n".join(_IA_BLOCK)
    text = f"CHAPTER ONE\n\nReal Marx text about the German ideology.\n\n{body}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.text for c in chunks] == ["Real Marx text about the German ideology."]


def test_dropping_crawl_chrome_does_not_renumber_the_paragraphs_after_it(tmp_path: Path):
    """The reason the filter lives in `_emit`: ¶ indices are assigned before
    it runs, so a dropped paragraph costs no `chunk_id` but its own. The
    crawl block sits mid-text in Die deutsche Ideologie, so a filter that
    renumbered would churn the whole work."""

    text = (
        "CHAPTER ONE\n\nFirst real paragraph.\n\n"
        "Organization: Internet Archive\n\n"
        "Second real paragraph.\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [(c.section, c.text) for c in chunks] == [
        ("Chapter One, ¶1", "First real paragraph."),
        ("Chapter One, ¶3", "Second real paragraph."),
    ]


def test_mlwerke_edition_note_alone_is_dropped(tmp_path: Path):
    text = f"CHAPTER ONE\n\n{_EDITION_NOTE}\n\nReal text.\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.text for c in chunks] == ["Real text."]


def test_edition_note_is_stripped_from_a_chunk_that_also_has_text(tmp_path: Path):
    """One of the 18 is not a standalone note: `Lohnarbeit und Kapital` ¶4
    carries the work's own title line and then the note. Measured on all 18,
    the note runs to the end of the paragraph (longest tail 162 chars), so
    stripping it leaves the title rather than cutting real prose."""

    title = 'Einleitung [zu Karl Marx\' "Lohnarbeit und Kapital" (Ausgabe 1891)]'
    text = f"CHAPTER ONE\n\n{title} {_EDITION_NOTE}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.text for c in chunks] == [title]


def test_prose_that_merely_mentions_the_archive_is_kept(tmp_path: Path):
    """The match is on the chrome line's own shape, not on a substring —
    Marx's editors write about archives, and a 100-char bibliographic note
    is exactly what the retrieval path cannot tell from real text."""

    prose = (
        "Die Redaktion dankt dem Internet Archive für die Bereitstellung der "
        "Scans, ohne die diese Ausgabe nicht möglich gewesen wäre."
    )
    text = f"CHAPTER ONE\n\n{prose}\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.text for c in chunks] == [prose]


def test_a_transcribers_credit_paragraph_is_dropped(tmp_path: Path):
    """Project Gutenberg's transcriber credit opens Locke's *Second
    Treatise* and is retrievable as though Locke wrote it — 566 characters
    about the McPherson edition and its copyright status. Exactly one chunk
    in the corpus begins this way, so the prefix rule reaches it and
    nothing else (#401)."""

    credit = (
        "Digitized by Dave Gowan. John Locke's “Second Treatise of Government” "
        "was published in 1690. The 1690 edition text is free of copyright."
    )
    text = f"CHAPTER ONE\n\n{credit}\n\nTo understand political power right.\n"
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.txt"))
    assert [c.text for c in chunks] == ["To understand political power right."]


# ---------- split_by_section: apparatus wearing a citation label (#385) ----------


def test_back_matter_after_the_final_section_is_not_part_of_it(tmp_path: Path):
    """Only the last section runs to end-of-file, so everything the volume
    prints after the body — bibliography, editor's notes, index — accretes
    onto it. `§244` of the *Encyclopaedia* is 118,716 chars of which ~950
    are Hegel, and it is still labelled `§244`."""

    text = (
        f"§1\n{_BODY_A}\n\n"
        f"§2\n{_BODY_B}\n\n"
        "Bibliography\n"
        "Hegel, Georg Wilhelm Friedrich. Enzyklopadie der philosophischen "
        "Wissenschaften, ed. Eva Moldenhauer (Frankfurt a.M.: Suhrkamp, 1970).\n"
    )
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§2"]
    assert chunks[-1].text == _BODY_B
    assert "Suhrkamp" not in chunks[-1].text


def test_the_index_heading_also_ends_the_final_section(tmp_path: Path):
    """The sibling volume cuts at `Index to Translation and Commentary`
    rather than `Bibliography`, and its final section legitimately ends
    with Hegel's closing quotation of *Metaphysics* XII.7 — so the
    boundary has to be the heading, not a size threshold."""

    text = (
        f"§576\n{_BODY_A}\n\n"
        f"§577\n{_BODY_B}\n"
        "Aristotle, Metaphysics, XII, 7\n"
        "Thinking that is in itself is of what is best in itself.\n\n"
        "Index to Translation and Commentary\n"
        "absent-mindedness 123-4\nabsolute actuality 17\n"
    )
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§576", "§577"]
    assert "Metaphysics" in chunks[-1].text
    assert "absent-mindedness" not in chunks[-1].text


def test_section_markers_before_the_works_first_section_are_front_matter(tmp_path: Path):
    """The editors' introduction cites `§ 24` and `§ 82` at line starts, so
    the splitter read them as section heads and gave everything up to the
    real `§1` a citation label. Those two chunks are `ord=0` and `ord=1` in
    the *Encyclopaedia* — they precede §1, which is what gives them away."""

    text = (
        f"§ 24\nA footnote in the editors' introduction, running on at length.\n\n"
        f"§ 82\nMore editorial matter, also long enough to clear the body filter.\n\n"
        f"§1\n{_BODY_A}\n\n"
        f"§2\n{_BODY_B}\n"
    )
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§2"]


def test_out_of_order_markers_are_kept_when_the_first_section_never_appears(tmp_path: Path):
    """The guard only fires when the work's opening section is actually
    present. An extraction that loses `§1` must not lose the whole work."""

    text = f"§ 24\n{_BODY_A}\n\n§ 82\n{_BODY_B}\n"
    chunks = list(corpus_parse.split_by_section(text, _make_work("section"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§24", "§82"]


def _front_matter_work() -> corpus_works.CorpusWork:
    return corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x",
        title="Test CorpusWork",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="section",
        front_matter_headings=("Preface to the first edition",),
    )


def test_front_matter_capture_prefers_the_body_over_the_table_of_contents(tmp_path: Path):
    """Each preface heading appears twice in the *Encyclopaedia*: once in
    the volume's table of contents and once over its own text, 2,000 chars
    later. Taking the first match captures the contents listing and leaves
    Hegel's preface in whatever runs after it."""

    text = (
        "Contents\n"
        "Preface to the first edition\n"
        "Preface to the second edition\n\n"
        "Preface to the first edition\n"
        f"{_BODY_A}\n\n"
        f"§1\n{_BODY_B}\n"
    )
    chunks = list(corpus_parse.split_by_section(text, _front_matter_work(), tmp_path / "x.pdf"))
    captured = [c for c in chunks if c.book == "Preface to the first edition"]
    assert [c.text for c in captured] == [_BODY_A]


def test_front_matter_headings_match_across_the_fi_ligature(tmp_path: Path):
    """PyMuPDF returns the heading as `Preface to the ﬁrst edition` (U+FB01),
    so a literal `first` never matches and the preface is silently not
    captured — the same failure as not configuring the heading at all."""

    text = f"Preface to the ﬁrst edition\n{_BODY_A}\n\n§1\n{_BODY_B}\n"
    chunks = list(corpus_parse.split_by_section(text, _front_matter_work(), tmp_path / "x.pdf"))
    assert [c.book for c in chunks] == ["Preface to the first edition", None]
    assert chunks[0].text == _BODY_A


def test_a_front_matter_heading_that_never_appears_is_skipped(tmp_path: Path):
    """The *Philosophy of Mind* configures no front matter and the
    *Encyclopaedia* names three prefaces; an edition that prints only some
    of them must still parse. A missing heading contributes nothing rather
    than raising."""

    text = f"§1\n{_BODY_A}\n\n§2\n{_BODY_B}\n"
    chunks = list(corpus_parse.split_by_section(text, _front_matter_work(), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == ["§1", "§2"]
    assert all(c.book is None for c in chunks)


# ---------- split_by_fable (#399) ----------


def _fable_work() -> corpus_works.CorpusWork:
    return corpus_works.CorpusWork(
        code="babrius_eng",
        title="Fables (Babrius)",
        translator="J. Davies",
        edition_year="1860",
        filenames=("babrius_eng.txt",),
        fmt="txt",
        locator="fable",
        lang="eng",
        corpus="aesop",
        author="Aesop",
        citation_system="paragraph",
    )


_FABLE_TEXT = (
    "# Babrius — Davies 1860 English verse\n"
    "\n[Fable 1: THE HUSBANDMAN WHO HAD LOST HIS MATTOCK]\n"
    "TRENCHING his vineyard once a husbandman\n"
    "\n"
    "His mattock lost ; and to inquire began,\n"
    "\n[Fable 2: THE GOATHERD AND THE SHE GOAT]\n"
    "A goatherd tried to bring his she-goat back,\n"
    "\n"
    "And, when she would not come, he threw a stone.\n"
)


def test_split_by_fable_emits_one_chunk_per_fable(tmp_path: Path):
    """Davies's scan carries OCR-inserted blank lines through the verse —
    2,307 of them in 6,171 lines — so the paragraph splitter emitted one
    chunk per line: 2,139 chunks at a 44-character median, none of which
    carries enough context to retrieve on. The fable is the citable unit
    and the extractor already marks it."""

    path = tmp_path / "babrius_eng.txt"
    path.write_text(_FABLE_TEXT)
    chunks = list(corpus_parse.split_by_fable(_FABLE_TEXT, _fable_work(), path))
    assert [c.section for c in chunks] == ["Fable 1", "Fable 2"]
    assert "TRENCHING his vineyard" in chunks[0].text
    assert "His mattock lost" in chunks[0].text
    assert "goatherd" not in chunks[0].text


def test_split_by_fable_keeps_the_title_with_its_fable(tmp_path: Path):
    """The title is Davies's, part of the work rather than apparatus, and
    it is the most retrievable line in a short verse fable."""

    path = tmp_path / "babrius_eng.txt"
    chunks = list(corpus_parse.split_by_fable(_FABLE_TEXT, _fable_work(), path))
    assert chunks[0].text.startswith("THE HUSBANDMAN WHO HAD LOST HIS MATTOCK")
    assert "GOATHERD" in chunks[1].text


def test_split_by_fable_drops_the_preamble_before_the_first_marker(tmp_path: Path):
    """The extractor's provenance header is not Babrius."""

    path = tmp_path / "babrius_eng.txt"
    chunks = list(corpus_parse.split_by_fable(_FABLE_TEXT, _fable_work(), path))
    assert all("Davies 1860 English verse" not in c.text for c in chunks)


def test_split_by_fable_handles_an_untitled_fable(tmp_path: Path):
    """11 of the 131 have no title the extractor could recover; they must
    still be emitted, and still under their own number."""

    text = "\n[Fable 7]\nA fable whose all-caps title the scan lost entirely.\n"
    path = tmp_path / "babrius_eng.txt"
    chunks = list(corpus_parse.split_by_fable(text, _fable_work(), path))
    assert [c.section for c in chunks] == ["Fable 7"]
    assert chunks[0].text == "A fable whose all-caps title the scan lost entirely."


def test_split_by_fable_skips_a_fable_with_neither_title_nor_words(tmp_path: Path):
    """`_emit` drops letter-free text — the lines of stars and glyph soup
    a bad page produces. A marker with no recoverable title over a body
    of nothing else yields no chunk, rather than a locator pointing at
    debris.

    A fable whose *title* survived is kept even if its body is debris:
    the title is Davies's text and prepending it is what makes the chunk
    non-empty. That asymmetry is deliberate, and neither case occurs in
    the current scan — the smallest real fable is 216 characters."""

    text = "\n[Fable 4]\n* * * * *\n. , ;\n\n[Fable 5: THE REAL ONE]\nA fable with actual words in it.\n"
    path = tmp_path / "babrius_eng.txt"
    chunks = list(corpus_parse.split_by_fable(text, _fable_work(), path))
    assert [c.section for c in chunks] == ["Fable 5"]


# ---------- min_paragraph_chars (#417) ----------


def _verse_work(floor: int | None) -> corpus_works.CorpusWork:
    return corpus_works.CorpusWork(
        code="dionysos_dithyramben",
        title="Dionysos-Dithyramben",
        translator="(Original)",
        edition_year="1888",
        filenames=("dionysos_dithyramben.html",),
        fmt="html",
        locator="chapter",
        lang="deu",
        corpus="nietzsche",
        author="Nietzsche",
        min_paragraph_chars=floor,
    )


_VERSE_BLOCK = (
    "NUR NARR! NUR DICHTER!\n\n"
    "Bei abgehellter Luft,\n\n"
    "wenn schon des Taus Tröstung\n\n"
    "zur Erde niederquillt,\n\n"
    "unsichtbar, auch ungehört\n\n"
    "denn zartes Schuhwerk trägt\n\n"
    "der Tröster Tau gleich allen Trostmilden\n\n"
)


def test_short_paragraphs_are_packed_up_to_the_floor(tmp_path: Path):
    """A verse text run through the paragraph splitter yields one chunk
    per line — 783 of them at a 27-character median for the
    *Dionysos-Dithyramben*, 99% of the work below the retrieval floor.
    The mirror of `max_paragraph_chars` (#397): pack rather than split."""

    path = tmp_path / "dionysos_dithyramben.html"
    chunks = list(corpus_parse.split_by_chapter(_VERSE_BLOCK, _verse_work(80), path))
    assert len(chunks) < 7  # one per line would be 7
    assert all(len(c.text) >= 60 for c in chunks[:-1])
    joined = " ".join(c.text for c in chunks)
    for line in ("Bei abgehellter Luft", "zur Erde niederquillt", "der Tröster Tau"):
        assert joined.count(line) == 1


def test_packing_never_crosses_a_heading(tmp_path: Path):
    """Each dithyramb is its own heading. A packer that ran past one
    would merge the end of one poem into the start of the next."""

    text = _VERSE_BLOCK + "\nKLAGE DER ARIADNE\n\n" + "Wer wärmt mich, wer liebt mich noch?\n\n"
    path = tmp_path / "dionysos_dithyramben.html"
    chunks = list(corpus_parse.split_by_chapter(text, _verse_work(4000), path))
    assert "Klage der Ariadne" in {c.book for c in chunks}
    ariadne = [c for c in chunks if "Ariadne" in (c.book or "")]
    assert ariadne
    assert all("Trostmilden" not in c.text for c in ariadne)


def test_no_floor_leaves_paragraph_chunking_untouched(tmp_path: Path):
    """The churn guard. Every other `chapter` work must keep one chunk
    per paragraph, or setting this knob on one work moves every
    `chunk_id` in the corpus."""

    path = tmp_path / "dionysos_dithyramben.html"
    chunks = list(corpus_parse.split_by_chapter(_VERSE_BLOCK, _verse_work(None), path))
    assert len(chunks) == 7


def test_editorial_heading_body_is_tagged_not_dropped(tmp_path):
    """Apparatus is kept and marked, so a reader can see it and search can
    demote it. Before #534 the body was deleted outright."""
    text = (
        "CHAPTER ONE\n\n"
        "The owl of Minerva spreads its wings only with the falling of dusk.\n\n"
        "EDITORIAL INTRODUCTION\n\n"
        "Hegel delivered these lectures five times between 1822 and 1831.\n"
    )
    # `_make_work` is the existing helper at tests/test_corpus_parse.py:47.
    # `locator="chapter"` selects `split_by_chapter`, the splitter work 712
    # uses and the one carrying the editorial-heading sweep.
    chunks = list(corpus_parse.split_by_chapter(text, _make_work("chapter"), tmp_path / "x.pdf"))

    by_type = {c.block_type: c for c in chunks}
    assert "editorial" in by_type, [c.section for c in chunks]
    assert "Hegel delivered these lectures" in by_type["editorial"].text
    # The body chapter is untouched and still untagged.
    assert any(c.block_type is None and "owl of Minerva" in c.text for c in chunks)


def test_block_type_precedence_heading_tag_over_work_default(tmp_path: Path):
    """`_emit`'s `block_type=block_type or work.block_type` (split_paragraphic.py)
    has two halves to protect, mirroring `pr_notes` in
    `authors/hegel_works.py` (`locator="chapter"`, `block_type="note"`):

    (a) with no heading-level tag, the work-level default ("note") still
        applies — a bare `block_type=block_type` would silently wipe it.
    (b) with a heading-level tag ("editorial"), it wins over the work-level
        default rather than being clobbered by it.
    """
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="x",
        title="Test CorpusWork",
        translator="T",
        edition_year="2000",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="chapter",
        block_type="note",
    )
    text = (
        "CHAPTER ONE\n\n"
        "ordinary endnote body under the work's own note typing.\n\n"
        "EDITORIAL INTRODUCTION\n\n"
        "editorial body that must outrank the work's note default.\n"
    )
    chunks = list(corpus_parse.split_by_chapter(text, work, tmp_path / "x.pdf"))
    ordinary = next(c for c in chunks if "ordinary endnote body" in c.text)
    editorial = next(c for c in chunks if "editorial body" in c.text)
    # (a) No heading tag fired for the ordinary chapter — the work-level
    # default survives instead of being overwritten with None.
    assert ordinary.block_type == "note"
    # (b) The editorial heading's tag outranks the work-level default.
    assert editorial.block_type == "editorial"


# ---------- #495 / #537 / #542: editorial headings and A/B markers ----------


def test_kant_ab_marker_tolerates_ocr_damaged_roman_numerals():
    """#495 proposed tightening `[ivxlcdm]{1,8}` to a real roman-numeral
    pattern because it also matches the German word "Bild" (B + "ild").
    Measured 2026-09-11: doing that breaks 14 **real** markers in the
    only work this splitter sees, where OCR read capital `I` as
    lowercase `l` -- `BXXVl` for `BXXVI`, `AVll` for `AVII`, `BXlX` for
    `BXIX`. The permissive alphabet is what tolerates that damage, so
    this is a guard against re-tightening it without an OCR demangle.
    """

    from minerva.corpus.split_kant import _KANT_AB_MARKER_RE

    for damaged in ("BXXVl", "AVll", "AVlll", "AXIl", "BXlX", "BXXlll", "BXXXlX"):
        assert _KANT_AB_MARKER_RE.match(damaged) is not None, damaged


def test_split_by_kant_ab_tags_editorial_material_instead_of_unattributing_it(
    tmp_path: Path,
):
    """#537/#542: on an editorial chapter heading the splitter flushed,
    set `current_heading = None` and continued — discarding the heading
    but emitting the body under a null heading, i.e. as unattributed
    Kant. #534 settled corpus-wide that apparatus is tagged, not
    dropped; this is the same call site three lines further on."""

    text = (
        "A 47\n"
        "Real Kant prose about the categories, at length and in his own voice.\n"
        "Editorial Introduction <A>\n"
        "The translator explains the Cambridge edition's conventions here.\n"
    )
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="kx",
        title="Test Kant",
        translator="T",
        edition_year="1781",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="ab",
        lang="eng",
    )
    p = tmp_path / "x.pdf"
    chunks = list(corpus_parse.split_by_kant_ab(text, work, p))

    editorial = [c for c in chunks if c.block_type == "editorial"]
    assert editorial, "the translator's explanation should survive, tagged"
    assert any("Cambridge edition" in c.text for c in editorial)
    assert all(c.book == "Editorial Introduction" for c in editorial)
    # And Kant's own prose is untouched and untagged.
    kant = [c for c in chunks if c.block_type != "editorial"]
    assert any("categories" in c.text for c in kant)


def test_split_zeno_pages_tags_an_editorial_page_instead_of_dropping_it(
    tmp_path: Path,
):
    """#542: the site `continue`s on a match, discarding the whole page.
    Its comment argues for that ("drop it rather than attributing it to
    the work's author") — which is the policy #534 reversed."""

    html = (
        "<!-- ZENO_PAGE: /Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Test+Werk/Vorrede -->\n"
        '<div id="zenoCOText"><p>Hegels eigener Text steht hier.</p></div>\n\n'
        "<!-- ZENO_PAGE: /Philosophie/M/Hegel,+Georg+Wilhelm+Friedrich/Test+Werk/Editorial+Introduction -->\n"
        '<div id="zenoCOText"><p>The editor describes the manuscript sources.</p></div>\n'
    )
    p = tmp_path / "test.html"
    p.write_text(html, encoding="utf-8")
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="t_de",
        title="Test Werk",
        translator="(Original)",
        edition_year="1820",
        filenames=("test.html",),
        fmt="html",
        locator="chapter",
        lang="deu",
    )
    chunks = list(corpus_parse.split_zeno_pages(html, work, p))

    editorial = [c for c in chunks if c.block_type == "editorial"]
    assert editorial, "the editorial page should survive, tagged"
    assert any("manuscript sources" in c.text for c in editorial)
    assert any("eigener Text" in c.text for c in chunks if c.block_type != "editorial")


def test_a_note_rejected_by_emit_stays_in_the_body_instead_of_vanishing(tmp_path: Path):
    """#541: `split_trailing_notes` excises the note from the body before
    `_emit` runs, so when `_emit` rejects the note — editors' footnotes
    routinely carry the `SURNAME, FIRSTNAME. Title. City, Year.` shape
    `_looks_like_bibliography` exists to catch — the text is gone from
    the corpus entirely. Not misclassified: gone.

    Measured 2026-09-11: 301 notes emitted across the corpus, 0 rejected,
    so this is a latent path. The fix keeps the text in the body rather
    than adding a diagnostic, because a count of lost prose is not a
    substitute for the prose.
    """

    note = (
        "3. CAIRD, EDWARD. The Evolution of Religion. Glasgow, 1893. "
        "4. STIRLING, JAMES. The Secret of Hegel. London, 1865. "
        "5. WALLACE, WILLIAM. Prolegomena. Oxford, 1894."
    )
    body = "Hegel writes at length on the Greek world and its religion.3 And so it stands."
    work = corpus_works.CorpusWork(
        corpus="hegel",
        author="Hegel",
        code="h_en",
        title="Test Hegel",
        translator="T",
        edition_year="1837",
        filenames=("x.pdf",),
        fmt="pdf",
        locator="chapter",
        lang="eng",
        page_furniture=True,
    )
    chunks = list(
        corpus_parse._split_chapter_block(work, tmp_path / "x.pdf", "Chapter", f"{body} {note}")
    )
    all_text = " ".join(c.text for c in chunks)
    assert "CAIRD, EDWARD" in all_text, "the rejected note must not disappear"
    assert "WALLACE, WILLIAM" in all_text


def test_parse_file_refuses_an_epub_without_a_structured_locator(tmp_path: Path):
    # The generic EPUB extractor is gone (#554): it dropped editorial spine
    # items before any chunk existed to tag, and no registered source used
    # it. An EPUB now needs a structure-aware splitter, as Hegel's PR has;
    # the file is never opened, so an empty one is enough to prove it.
    from minerva.corpus.pipeline import parse_file

    epub = tmp_path / "x.epub"
    epub.write_bytes(b"")
    work = _make_work("chapter")
    with pytest.raises(ValueError, match="structured"):
        next(parse_file(epub, work))


def test_split_by_kant_ab_reads_markers_and_repairs_misread_roman_pages(tmp_path: Path):
    text = (
        "Title page of the work.\n"
        "Axill\n"
        "Preface page thirteen.\n"
        "A 11\n"
        "Preface page two, its numeral misread.\n"
        "B 12\n"
        "Preface page with an arabic number that is no known misreading.\n"
        "A 40\nOne.\nA 41\nTwo.\nA 42\nThree.\nA 43\nFour.\nA 44\nFive.\nA 45\nSix.\n"
        "Section II. On Time <B>\n"
        "A449/B477\n"
        "Passage in both editions.\n"
        "B 11\n"
        "Body page eleven.\n"
        "B 12\n"
    )
    chunks = list(corpus_parse.split_by_kant_ab(text, _make_work("kant_ab"), tmp_path / "x.pdf"))
    assert [c.section for c in chunks] == [
        "¶1",
        "Axiii",
        "Aii",
        "B12",
        "A40",
        "A41",
        "A42",
        "A43",
        "A44",
        "A45",
        "A449",
        "B11",
    ]
    assert [c.book for c in chunks[-3:]] == [None, "Section II. On Time", "Section II. On Time"]
    assert len({c.chunk_id for c in chunks}) == len(chunks)


def test_split_zeno_pages_reads_a_page_without_paragraph_elements(tmp_path: Path):
    html = (
        "<!-- ZENO_PAGE: /P/W -->\n<div id='zenoCOText'></div>\n"
        "<!-- ZENO_PAGE: /P/W/A -->\n"
        "<div class='zenoCOHeader'>Kopf</div><div id='zenoCOText'>Nur nackter Text.</div>\n"
    )
    chunks = list(corpus_parse.split_zeno_pages(html, _make_work("chapter"), tmp_path / "x.html"))
    assert [(c.section, c.text) for c in chunks] == [("A, ¶1", "Nur nackter Text.")]


def test_split_zeno_pages_types_kants_remarks_page_by_page(tmp_path: Path):
    html = (
        "<!-- ZENO_PAGE: /P/W -->\n<p>Titel des Werks.</p>\n"
        "<!-- ZENO_PAGE: /P/W/A -->\n<p>Anmerkung</p><p>Der Text der Anmerkung.</p>\n"
        "<!-- ZENO_PAGE: /P/W/B -->\n<p>Wieder der Haupttext.</p>\n"
    )
    work = dataclasses.replace(_make_work("chapter"), author="Kant")
    chunks = list(corpus_parse.split_zeno_pages(html, work, tmp_path / "x.html"))
    assert [c.block_type for c in chunks] == [None, "remark", "remark", None]


# ---------- parse_file / parse_dir dispatch ----------


def _parse_named(tmp_path: Path, name: str, content: str, locator: str) -> list:
    path = tmp_path / name
    path.write_text(content, encoding="utf-8")
    return list(corpus_parse.parse_file(path, _make_work(locator)))


@pytest.mark.parametrize(
    ("name", "locator", "content", "section"),
    [
        (
            "pr_de.html",
            "pr_de_structured",
            '<h4>§ 1</h4><p class="zenoPLm4n0">Hauptsatz.</p>',
            "§1",
        ),
        (
            "ethica_ll_1.HTM",
            "spinoza_ethica",
            "<p>PROPOSITIO I : Substantia prior est.</p>",
            "E I, P1",
        ),
        ("objections_rep1.html", "descartes_objections", "<p>Une réponse.</p>", "Rép. I, ¶ 1"),
        ("me23_049.htm", "kapital_mew", "<title>Vorwort</title><p>Text.</p>", "Vorwort, ¶ 1"),
        (
            "nachlass.html",
            "ekgwb",
            '<div class="div1"><div class="head">25[1]</div>Ein Gedanke.</div>',
            "NF-2000,25[1]",
        ),
        # The page markers win over the locator.
        ("dump.html", "ekgwb", "<!-- ZENO_PAGE: /P/W -->\n<p>Ein Absatz.</p>", "¶1"),
        ("plain.html", "chapter", "<p>Just one paragraph.</p>", "¶1"),
        ("plain.txt", "chapter", "Just one paragraph.", "¶1"),
        # No § anywhere: the chapter splitter takes over.
        ("fallback.txt", "section", "Just one paragraph.", "¶1"),
        (
            "staat.hocr",
            "stephanus_de",
            "<!-- MDZ_PAGE: 1 -->"
            "<span class='ocrx_word' title='bbox 10 10 60 40'>BUCH</span>"
            "<span class='ocrx_word' title='bbox 900 100 950 130'>327</span>"
            "<span class='ocrx_word' title='bbox 10 200 60 230'>Ich</span>",
            "327",
        ),
    ],
)
def test_parse_file_picks_the_splitter_for_the_format(
    tmp_path: Path, name: str, locator: str, content: str, section: str
):
    assert [c.section for c in _parse_named(tmp_path, name, content, locator)] == [section]


def test_parse_file_leaves_xml_to_the_tei_parsers(tmp_path: Path):
    assert _parse_named(tmp_path, "x_grc.xml", "<TEI/>", "chapter") == []


def test_parse_file_refuses_an_unknown_extension(tmp_path: Path):
    with pytest.raises(ValueError, match=r"unsupported file extension '\.docx' for x\.docx"):
        _parse_named(tmp_path, "x.docx", "text", "chapter")


def test_parse_dir_runs_every_work_a_file_holds_and_names_unknown_files(tmp_path: Path, capsys):
    (tmp_path / "a.txt").write_text("One paragraph.", encoding="utf-8")
    (tmp_path / "b.txt").write_text("Unclaimed.", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    works = [
        dataclasses.replace(_make_work("chapter", code=c), title=f"Work {c}")
        for c in ("one", "two")
    ]

    def find_works(name: str) -> list[corpus_works.CorpusWork]:
        return works if name == "a.txt" else []

    chunks = list(
        corpus_parse.parse_dir(tmp_path, lambda _name: None, label="lab", find_works=find_works)
    )
    assert [c.work for c in chunks] == ["Work one", "Work two"]
    assert capsys.readouterr().out == "lab: skipping unknown file 'b.txt'\n"

    # Without the plural lookup each file has at most one work.
    single = corpus_parse.parse_dir(
        tmp_path, lambda name: works[0] if name == "a.txt" else None, label="lab"
    )
    assert [c.work for c in single] == ["Work one"]
