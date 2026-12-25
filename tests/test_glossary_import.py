"""Regression tests for `minerva.glossary_import` internals — the
IN-list batching in `_chunk_rows` (works >999 chunks, e.g. Psalms)
and the dry-run term-id sentinel."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from minerva import store
from minerva.glossary_import import _chunk_rows, _ensure_term, apply_spec
from minerva.glossary_spec import (
    GlossarySpec,
    RelatedLemma,
    Term,
    TranslationApply,
    WorkApply,
)


@pytest.fixture
def big_work_db(tmp_path: Path) -> tuple[sqlite3.Connection, list[str]]:
    """A work with 1,050 chunks — past SQLite's historical 999
    bound-variable cap that the unbatched IN-list used to blow."""

    conn = store.open_db(tmp_path / "g.sqlite")
    conn.row_factory = sqlite3.Row
    conn.execute(
        "INSERT INTO works(id, author, title, original_language, citation_system) "
        "VALUES (1, 'Anon', 'Psalmi', 'lat', 'paragraph')"
    )
    cur = conn.execute(
        "INSERT INTO editions(work_id, name, language, year) VALUES (1, 'Vulgata', 'lat', 1592)"
    )
    eid = int(cur.lastrowid)
    n = 1050
    conn.executemany(
        # `work_id` mirrors the edition's, as `insert_chunks` writes it —
        # `chunks_full` inner-joins `works` on it since migration 0030 (#339).
        "INSERT INTO chunks(chunk_id, edition_id, translation_id, work_id, lang, section, "
        "source_file, text, ord) VALUES (?,?,?,?,?,?,?,?,?)",
        [(f"ps-{i:04d}", eid, None, 1, "lat", f"§{i}", "x", f"text {i}", i) for i in range(n)],
    )
    conn.commit()
    return conn, [f"ps-{i:04d}" for i in range(n)]


def test_chunk_rows_batches_past_sqlite_variable_cap(big_work_db) -> None:
    conn, ids = big_work_db
    # Pin the per-statement bound-variable cap to the historical 999 so
    # the regression reproduces even on modern SQLite builds (~32k cap).
    conn.setlimit(sqlite3.SQLITE_LIMIT_VARIABLE_NUMBER, 999)
    out = _chunk_rows(conn, ids)
    assert len(out) == len(ids)
    # ord ordering must hold across batch boundaries.
    assert [r[0] for r in out] == ids
    assert out[0][1] == "§0"
    assert out[-1][1] == "§1049"


def test_chunk_rows_empty_input(big_work_db) -> None:
    conn, _ids = big_work_db
    assert _chunk_rows(conn, []) == []


def test_dry_run_term_sentinels_negative_unique_and_non_writing(tmp_path: Path) -> None:
    """The dry-run sentinel must never collide with a real (positive)
    PK — the old `-abs(hash(...)) | 1` could yield -1 == a plausible id
    space collision at hash()==0 and varied under hash randomization."""

    conn = store.open_db(tmp_path / "t.sqlite")
    conn.row_factory = sqlite3.Row
    seen: set[int] = set()
    for form in ("λόγος", "ψυχή", "ἀρετή"):
        term = Term(lemma=form, source_form=form, short_gloss="g", long_description="d")
        tid = _ensure_term(conn, "grc", term, dry_run=True)
        assert tid < 0
        seen.add(tid)
    assert len(seen) == 3
    assert conn.execute("SELECT COUNT(*) FROM terms").fetchone()[0] == 0


def test_dry_run_returns_real_id_for_existing_term(tmp_path: Path) -> None:
    conn = store.open_db(tmp_path / "t.sqlite")
    conn.row_factory = sqlite3.Row
    term = Term(lemma="λόγος", source_form="λόγος", short_gloss="g", long_description="d")
    real_id = _ensure_term(conn, "grc", term, dry_run=False)
    assert real_id > 0
    assert _ensure_term(conn, "grc", term, dry_run=True) == real_id


# ---------- #543 / #556: section shapes the parser chain refuses ----------


def test_note_sibling_sections_parse_to_a_locator():
    """#543: the page-furniture pass emits editors' footnotes as sibling
    chunks with `section` = "<heading>, ¶N.note". `_HEGEL_SECTION_RE`
    anchors after the digits, so every one of them returned None and was
    skipped — 301 chunks in the live corpus, measured 2026-09-11.

    The `¶N.note` shape is deliberate: `section` feeds `_make_chunk_id`,
    so numbering notes into the ¶ sequence would re-id every chunk after
    each insertion.
    """

    from minerva.glossary_import import _section_payload

    got = _section_payload("paragraph", "Editorial Introduction, ¶1.note")
    assert got is not None
    assert got["payload"]["paragraph"] == 1
    assert got["payload"]["section"] == "Editorial Introduction"


def test_over_cap_paragraph_pieces_parse_to_a_locator():
    """The same anchor refused `¶N.k`, the pre-existing convention for
    an over-cap paragraph split into pieces — 32 chunks live. #543
    flagged this as likely but unverified; it reproduces."""

    from minerva.glossary_import import _section_payload

    got = _section_payload("paragraph", "May It Please Your Lordship, ¶1.2")
    assert got is not None
    assert got["payload"]["paragraph"] == 1


def test_note_sibling_sorts_after_its_own_paragraph_and_before_the_next():
    """A note belongs to its paragraph, so it must sort inside it —
    otherwise the locator parses but orders wrongly, which is worse than
    refusing."""

    from minerva.glossary_import import _section_payload

    keys = [
        _section_payload("paragraph", f"Intro, {s}")["sort_key"] for s in ("¶1", "¶1.note", "¶2")
    ]
    assert keys == sorted(keys), keys
    assert len(set(keys)) == 3


def test_an_out_of_range_verse_is_skipped_not_raised():
    """#556: `_section_payload` documents "returns None when no parser
    matches", and its caller has no try/except. `format_sort_key` sits
    outside the try that catches LocationError, so a section the parser
    accepts but the encoder rejects escapes as an exception and aborts
    the whole glossary import. One chunk in the corpus does this:
    `Lam 3:711` (#557)."""

    from minerva.glossary_import import _section_payload

    assert _section_payload("bcv", "Lam 3:711") is None


def test_bekker_sections_still_resolve_through_the_bekker_branch():
    """#556 moved `format_sort_key` inside the bekker branch's try, so
    the success path through it needs pinning."""

    from minerva.glossary_import import _section_payload

    got = _section_payload("bekker", "1094a13")
    assert got is not None
    assert got["payload"]["kind"] == "bekker"
    assert got["sort_key"]


def test_declared_system_parser_resolves_when_no_fallback_matches():
    """`A47` matches neither paragraph-local, bekker, nor the Hegel
    shape, so it is the declared-system parser at the end of the chain
    that resolves it — the branch #556 split in two.
    """

    from minerva.glossary_import import _section_payload

    got = _section_payload("kant_ab", "A47")
    assert got is not None
    assert got["payload"]["kind"] == "kant_ab"
    assert got["payload"]["page"] == 47


def test_a_section_no_parser_matches_returns_none_silently(capsys):
    """The ordinary skip: 56,675 chunks corpus-wide. It must stay silent
    — #556 names only the malformed-locator case, and naming this one
    would print once per skipped chunk."""

    from minerva.glossary_import import _section_payload

    assert _section_payload("stephanus", "not a locator at all") is None
    assert capsys.readouterr().out == ""


# ---------- apply_spec, end to end ----------


@pytest.fixture
def curated_db(tmp_path: Path) -> sqlite3.Connection:
    """Two German works, one with a translation to render into. Chunk
    `p3` has a section no parser accepts."""

    conn = store.open_db(tmp_path / "curated.sqlite")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        INSERT INTO works(id, author, title, original_language, citation_system) VALUES
            (1, 'Hegel', 'Phänomenologie', 'deu', 'paragraph'),
            (2, 'Hegel', 'Logik', 'deu', 'paragraph');
        INSERT INTO editions(id, work_id, name, language, year) VALUES
            (1, 1, 'A', 'deu', 1807), (2, 2, 'B', 'deu', 1812);
        INSERT INTO translations(id, work_id, translator_name, year, language)
            VALUES (1, 1, 'Miller', 1977, 'eng');
        INSERT INTO chunks(chunk_id, edition_id, work_id, lang, section, source_file, text, ord)
        VALUES
            ('p1', 1, 1, 'deu', 'Vorrede, ¶1', 'x', 'Der Geist ist Geist.', 0),
            ('p2', 1, 1, 'deu', 'Vorrede, ¶2', 'x', 'Kein Treffer.', 1),
            ('p3', 1, 1, 'deu', 'unparseable', 'x', 'Der Geist.', 2),
            ('l1', 2, 2, 'deu', '¶1', 'x', 'Das Sein des Geistes.', 0);
        INSERT INTO chunk_lemmas
            (chunk_id, token_index, surface_form, surface_start, surface_end, lemma, pos)
        VALUES ('l1', 3, 'Geistes', 13, 20, 'Geist', 'NOUN');
        """
    )
    conn.commit()
    return conn


def _geist(**over) -> Term:
    fields = {
        "lemma": "Geist",
        "source_form": "Geist",
        "short_gloss": "spirit",
        "long_description": "d",
        "search_forms": ("Geist",),
        "apply_to": (
            WorkApply(
                work_title="Phänomenologie",
                edition_id=1,
                translations=(TranslationApply(rendering="Spirit", translation_id=1),),
            ),
            WorkApply(work_title="Logik", edition_id=2),
        ),
    }
    return Term(**{**fields, **over})


def _spec(*terms: Term) -> GlossarySpec:
    return GlossarySpec(version=1, language="deu", author="Hegel", terms=terms)


def _occurrences(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(r)
        for r in conn.execute(
            "SELECT source_chunk_id, source_start, source_end, source_form_snapshot "
            "FROM term_occurrences ORDER BY source_chunk_id, source_start"
        )
    ]


P1_SITES = [("p1", 4, 9, "Geist"), ("p1", 14, 19, "Geist")]


def test_apply_spec_records_renderings_and_every_surface_match(curated_db) -> None:
    report = apply_spec(curated_db, _spec(_geist()))
    assert _occurrences(curated_db) == [("l1", 13, 18, "Geist"), *P1_SITES]
    assert (report.terms_upserted, report.renderings_upserted) == (1, 1)
    assert report.occurrences_inserted == 3
    assert report.occurrences_unparseable_locator == 1
    assert report.per_work_counts == {
        "Phänomenologie": {"ins": 2, "skip": 0},
        "Logik": {"ins": 1, "skip": 0},
    }
    rendering = curated_db.execute("SELECT default_rendering FROM term_renderings").fetchone()
    assert rendering[0] == "Spirit"


def test_apply_spec_twice_adds_nothing_the_second_time(curated_db) -> None:
    apply_spec(curated_db, _spec(_geist()))
    before = _occurrences(curated_db)
    report = apply_spec(curated_db, _spec(_geist()))
    assert (report.occurrences_inserted, report.occurrences_skipped_duplicate) == (0, 3)
    assert _occurrences(curated_db) == before


def test_a_dry_run_counts_without_writing(curated_db) -> None:
    report = apply_spec(curated_db, _spec(_geist()), dry_run=True)
    assert report.occurrences_inserted == 3
    assert _occurrences(curated_db) == []
    assert curated_db.execute("SELECT COUNT(*) FROM terms").fetchone()[0] == 0


def test_only_work_leaves_the_other_works_alone(curated_db) -> None:
    report = apply_spec(curated_db, _spec(_geist()), only_work="Phänomenologie")
    assert _occurrences(curated_db) == P1_SITES
    assert list(report.per_work_counts) == ["Phänomenologie"]


def test_without_search_forms_the_lemma_table_supplies_the_sites(curated_db) -> None:
    apply_spec(curated_db, _spec(_geist(search_forms=())))
    assert _occurrences(curated_db) == [("l1", 13, 20, "Geistes")]


def test_relations_to_unknown_terms_are_skipped(curated_db) -> None:
    related = (RelatedLemma(lemma="Sein", relation_kind="see_also"), RelatedLemma(lemma="Nichts"))
    sein = _geist(lemma="Sein", source_form="Sein", search_forms=("Sein",), apply_to=())
    report = apply_spec(curated_db, _spec(_geist(related=related, apply_to=()), sein))
    assert report.relations_upserted == 1


def test_a_failure_part_way_rolls_the_whole_spec_back(curated_db) -> None:
    broken = _geist(
        lemma="Sein",
        source_form="Sein",
        apply_to=(
            WorkApply(
                work_title="Logik",
                edition_id=2,
                translations=(TranslationApply(rendering="Being", translation_id=99),),
            ),
        ),
    )
    spec = _spec(_geist(), broken)
    with pytest.raises(sqlite3.IntegrityError):
        apply_spec(curated_db, spec)
    assert curated_db.execute("SELECT COUNT(*) FROM terms").fetchone()[0] == 0
    assert _occurrences(curated_db) == []


@pytest.mark.parametrize(
    ("system", "section", "expected"),
    [
        ("bekker", "1094a13", {"kind": "bekker"}),
        ("bekker", "1.¶2", {"kind": "paragraph", "chapter": 1, "paragraph": 2}),
        ("paragraph", "¶7", {"kind": "paragraph", "paragraph": 7}),
        # Reads as Bekker too, which used to win (#1102).
        ("stephanus", "514a", {"kind": "stephanus", "page": 514, "section": "a"}),
    ],
)
def test_each_section_shape_parses_to_its_own_locator(system, section, expected) -> None:
    from minerva.glossary_import import _section_payload

    got = _section_payload(system, section)
    assert got is not None
    assert expected.items() <= got["payload"].items()


@pytest.mark.parametrize(
    ("system", "section"),
    [
        ("bekker", ""),
        ("bekker", "nowhere"),
        ("bekker", None),
        # Half of a chapter of Epictetus, not a Bekker page (#1102).
        ("paragraph", "29a"),
    ],
)
def test_a_section_no_parser_accepts_has_no_locator(system, section) -> None:
    from minerva.glossary_import import _section_payload

    assert _section_payload(system, section) is None


def test_a_chunk_without_a_section_is_counted_not_fatal(curated_db) -> None:
    curated_db.execute("UPDATE chunks SET section = NULL WHERE chunk_id = 'p1'")
    curated_db.commit()
    report = apply_spec(curated_db, _spec(_geist()))
    assert report.occurrences_unparseable_locator == 2
    assert _occurrences(curated_db) == [("l1", 13, 18, "Geist")]


def test_surface_offsets_index_the_text_as_stored(curated_db) -> None:
    """#1102: the search runs on NFC text, the Reader slices the stored text."""

    decomposed = "a\u0308 Mu\u0308he"
    curated_db.execute("UPDATE chunks SET text = ? WHERE chunk_id = 'p1'", (decomposed,))
    curated_db.commit()
    apply_spec(curated_db, _spec(_geist(search_forms=("M\u00fche",))), only_work="Phänomenologie")
    assert _occurrences(curated_db) == [("p1", 3, 8, "Mu\u0308he")]
    assert decomposed[3:8] == "Mu\u0308he"


def test_a_lemma_match_cuts_its_snippet_from_the_stored_text(curated_db) -> None:
    text = "a\u0308" * 60 + " Geist " + "z" * 60
    start = text.index("Geist")
    curated_db.execute("UPDATE chunks SET text = ? WHERE chunk_id = 'l1'", (text,))
    curated_db.execute(
        "UPDATE chunk_lemmas SET surface_form = 'Geist', surface_start = ?, surface_end = ?",
        (start, start + 5),
    )
    curated_db.commit()
    apply_spec(curated_db, _spec(_geist(search_forms=())))
    snippet = curated_db.execute("SELECT context_snippet FROM term_occurrences").fetchone()[0]
    assert "Geist" in snippet
    assert snippet.count("z") == 39
