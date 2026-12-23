"""A re-ingest that changes a chunk's id but not its text keeps the
citations on it (#1054).

`chunk_id` hashes the section label, so correcting a label re-ids every
chunk under it. `index` deleted the citations of the old ids and `refs
build` found them again as new, unjudged rows: paid verdicts were lost and
rejected citations came back live.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

import pytest
from conftest import make_chunk

from minerva import store
from minerva.cli.index_cmd import cmd_index

NOTE = "3. Exode, xxvii, 17-20."


def _index(
    db: Path, *chunks: dict, incremental: bool = True, reset: bool = False
) -> sqlite3.Connection:
    jsonl = db.with_suffix(".jsonl")
    jsonl.write_text("\n".join(json.dumps(c) for c in chunks))
    args = argparse.Namespace(
        db=db,
        input=jsonl,
        reset=reset,
        incremental=incremental,
        corpora="renan" if incremental else "",
        from_ingest_only=False,
    )
    assert cmd_index(args) == 0
    return store.open_db(db)


def _renan(chunk_id: str, text: str = NOTE, **kw: object) -> dict:
    return (
        make_chunk(
            chunk_id=chunk_id,
            corpus="renan",
            author="Renan",
            work="Histoire",
            lang="fra",
            text=text,
        )
        | kw
    )


VERSE = make_chunk(chunk_id="verse", corpus="sacy", author="Sacy", work="Exodus", lang="fra")


def _cite(
    conn: sqlite3.Connection, source: str, *, status: str = "rejected", target: str = "verse"
) -> int:
    target_id = conn.execute("SELECT id FROM reference_targets LIMIT 1").fetchone()[0]
    row_id = conn.execute(
        "INSERT INTO cross_references (source_chunk_id, target_id, target_chunk_id, "
        " reference_type, source_method, curator_status, curated_by, curator_note, "
        " source_span_start, source_span_end, source_form_snapshot, "
        " emitted_reference_type, emitted_target_chunk_id) "
        "VALUES (?, ?, ?, 'cites', 'rule+embed+llm', ?, 'llm', 'why', 3, 19, "
        " 'Exode, xxvii, 17', 'cites', ?)",
        (source, target_id, target, status, target),
    ).lastrowid
    conn.commit()
    assert row_id is not None
    return row_id


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    rows = conn.execute(
        "SELECT id, source_chunk_id, curator_status, curator_note FROM cross_references ORDER BY id"
    )
    return [tuple(r) for r in rows]


@pytest.mark.parametrize("incremental", [True, False])
def test_a_verdict_follows_its_text_to_the_new_id(tmp_path: Path, incremental: bool) -> None:
    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("old"), incremental=False)
    row = _cite(conn, "old")
    conn.close()

    conn = _index(db, VERSE, _renan("new", section="Livre I"), incremental=incremental)

    assert _rows(conn) == [(row, "new", "rejected", "why")]
    edition, live = conn.execute(
        "SELECT x.source_edition_id, c.edition_id FROM cross_references x "
        "JOIN chunks c ON c.chunk_id = x.source_chunk_id"
    ).fetchone()
    assert edition == live
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_a_citation_on_changed_text_is_still_dropped(tmp_path: Path) -> None:
    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("old"), incremental=False)
    _cite(conn, "old")
    conn.close()

    conn = _index(db, VERSE, _renan("new", text=NOTE + " Cf. Jos., B. J."))

    assert _rows(conn) == []


def test_repeated_text_is_paired_in_order(tmp_path: Path) -> None:
    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("o1"), _renan("o2"), incremental=False)
    first, second = _cite(conn, "o1", status="auto"), _cite(conn, "o2")
    conn.close()

    conn = _index(db, VERSE, _renan("n1"), _renan("n2"))

    assert [r[:3] for r in _rows(conn)] == [(first, "n1", "auto"), (second, "n2", "rejected")]


def test_an_uneven_repeat_is_not_guessed(tmp_path: Path) -> None:
    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("o1"), _renan("o2"), incremental=False)
    _cite(conn, "o1")
    conn.close()

    conn = _index(db, VERSE, _renan("n1"))

    assert _rows(conn) == []


def test_a_surviving_twin_is_not_a_new_home(tmp_path: Path) -> None:
    """`twin` was there before, with citations of its own."""

    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("old"), _renan("twin"), incremental=False)
    _cite(conn, "old")
    conn.close()

    conn = _index(db, VERSE, _renan("twin"))

    assert _rows(conn) == []


def test_another_work_is_not_a_new_home(tmp_path: Path) -> None:
    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("old"), incremental=False)
    _cite(conn, "old")
    conn.close()

    conn = _index(db, VERSE, _renan("new", work="Vie de Jésus"))

    assert _rows(conn) == []


def test_a_target_follows_its_text_too(tmp_path: Path) -> None:
    """Both the live target and the emitted one, or the next `refs build`
    would miss the row and add a copy beside it (#801)."""

    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("src", text="cites"), _renan("old"), incremental=False)
    _cite(conn, "src", target="old")
    conn.close()

    conn = _index(db, VERSE, _renan("src", text="cites"), _renan("new"))

    row = conn.execute(
        "SELECT target_chunk_id, emitted_target_chunk_id FROM cross_references"
    ).fetchone()
    assert tuple(row) == ("new", "new")


@pytest.mark.parametrize("incremental", [True, False])
def test_a_verdict_stays_with_its_translation(tmp_path: Path, incremental: bool) -> None:
    """Two translations share a sentence and swap places in the file."""

    db = tmp_path / "a.sqlite"
    a = {"lang": "deu", "translator": "Teuffel"}
    b = {"lang": "deu", "translator": "Wiegand"}
    conn = _index(db, VERSE, _renan("a1", **a), _renan("b1", **b), incremental=False)
    row = _cite(conn, "a1")
    conn.close()

    conn = _index(db, VERSE, _renan("b2", **b), _renan("a2", **a), incremental=incremental)

    assert _rows(conn) == [(row, "a2", "rejected", "why")]


def test_the_log_counts_both_ends(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "a.sqlite"
    conn = _index(db, VERSE, _renan("src", text="cites"), _renan("old"), incremental=False)
    _cite(conn, "src", target="old")
    _cite(conn, "old")
    conn.close()

    _index(db, VERSE, _renan("src", text="cites"), _renan("new")).close()

    assert "1 by source and 1 by target followed their text" in capsys.readouterr().out


# ── A note split off into a chunk of its own (#1059) ──────────────────

HEAD = "ennemis de Dieu. Son zèle était sans limites et son autorité presque nulle."


def _cite_at(conn: sqlite3.Connection, source: str, text: str) -> int:
    form = "Exode, xxvii, 17"
    row = _cite(conn, source)
    start = text.rindex(form)
    conn.execute(
        "UPDATE cross_references SET source_form_snapshot = ?, source_span_start = ?, "
        "source_span_end = ? WHERE id = ?",
        (form, start, start + len(form), row),
    )
    conn.commit()
    return row


def _sites(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(r)
        for r in conn.execute(
            "SELECT x.id, x.source_chunk_id, x.curator_status, "
            "       substr(c.text, x.source_span_start + 1, x.source_span_end - x.source_span_start) "
            "FROM cross_references x JOIN chunks c ON c.chunk_id = x.source_chunk_id ORDER BY x.id"
        )
    ]


@pytest.mark.parametrize("kept", ["old", "head"])
def test_a_verdict_follows_a_note_into_its_own_chunk(tmp_path: Path, kept: str) -> None:
    """Whether the chunk it leaves keeps its id or not."""

    db, whole = tmp_path / "a.sqlite", f"{HEAD}\n{NOTE}"
    conn = _index(db, VERSE, _renan("old", text=whole), incremental=False)
    row = _cite_at(conn, "old", whole)
    conn.close()

    conn = _index(db, VERSE, _renan(kept, text=HEAD), _renan("note", text=NOTE))

    assert _sites(conn) == [(row, "note", "rejected", "Exode, xxvii, 17")]


def test_a_citation_still_in_the_kept_chunk_stays(tmp_path: Path) -> None:
    db = tmp_path / "a.sqlite"
    whole = f"{NOTE}\n{HEAD}\n4. Autre note, sans renvoi."
    conn = _index(db, VERSE, _renan("old", text=whole), incremental=False)
    row = _cite_at(conn, "old", whole)
    conn.close()

    conn = _index(
        db,
        VERSE,
        _renan("old", text=f"{NOTE}\n{HEAD}"),
        _renan("note", text="4. Autre note, sans renvoi."),
    )

    assert _sites(conn) == [(row, "old", "rejected", "Exode, xxvii, 17")]


def test_a_note_split_off_two_chunks_is_not_guessed(tmp_path: Path) -> None:
    """The same note ended both; only one copy came back."""

    db, first, second = tmp_path / "a.sqlite", f"{HEAD}\n{NOTE}", f"Autre texte.\n{NOTE}"
    conn = _index(db, VERSE, _renan("o1", text=first), _renan("o2", text=second), incremental=False)
    _cite_at(conn, "o1", first)
    _cite_at(conn, "o2", second)
    conn.close()

    conn = _index(db, VERSE, _renan("h1", text=HEAD), _renan("note", text=NOTE))

    assert _rows(conn) == []


def test_a_note_that_came_back_twice_is_not_guessed(tmp_path: Path) -> None:
    db, whole = tmp_path / "a.sqlite", f"{HEAD}\n{NOTE}"
    conn = _index(db, VERSE, _renan("old", text=whole), incremental=False)
    _cite_at(conn, "old", whole)
    conn.close()

    conn = _index(db, VERSE, _renan("n1", text=NOTE), _renan("n2", text=NOTE))

    assert _rows(conn) == []


# ── `index --reset` (#1059) ───────────────────────────────────────────


@pytest.mark.parametrize("split", [False, True])
def test_a_verdict_follows_its_text_across_a_reset(tmp_path: Path, split: bool) -> None:
    db = tmp_path / "a.sqlite"
    whole = f"{HEAD}\n{NOTE}" if split else NOTE
    conn = _index(db, VERSE, _renan("old", text=whole), incremental=False)
    row = _cite_at(conn, "old", whole)
    conn.close()

    new = [_renan("new", text=NOTE)] + ([_renan("old", text=HEAD)] if split else [])
    conn = _index(db, VERSE, *new, incremental=False, reset=True)

    assert _sites(conn) == [(row, "new", "rejected", "Exode, xxvii, 17")]
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
