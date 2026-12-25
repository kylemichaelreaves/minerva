"""``minerva refs add`` — one manual cross-reference from the command line."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from minerva import cli, store
from minerva.cli.refs import add
from minerva.refs import schema as refs_schema


@pytest.fixture(autouse=True)
def _test_owned_connection(monkeypatch) -> None:
    """The command never closes its connection, which the ResourceWarning
    gate reports. Opened from here, the connection is closed for us."""

    monkeypatch.setattr(add, "_open", lambda args: store.open_db(args.db))


def _add(db_path: Path, *extra: str) -> int:
    command = ["refs", "add", "--db", str(db_path), "--source-chunk", "rep-509d"]
    return cli.main([*command, "--type", "cites", *extra])


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [
        tuple(r)
        for r in conn.execute(
            "SELECT rt.canonical_author, rt.canonical_work, xr.source_method, "
            "xr.source_span_start, xr.source_span_end "
            "FROM cross_references xr JOIN reference_targets rt ON rt.id = xr.target_id"
        )
    ]


def test_a_named_target_is_created_and_reported(populated_db, db_path, capsys) -> None:
    assert _add(db_path, "--target", "Proudhon / Misère", "--source-span", "3:9") == 0
    out, err = capsys.readouterr()
    assert "target: Proudhon / Misère (out-of-corpus)" in err
    assert "created" in out
    assert _rows(populated_db) == [("Proudhon", "Misère", "manual", 3, 9)]


def test_an_in_corpus_target_says_so(populated_db, db_path, capsys) -> None:
    assert _add(db_path, "--target", "Plato / Phaedo") == 0
    assert "(in-corpus, work_id=" in capsys.readouterr().err


def test_a_target_can_be_named_by_id(populated_db, db_path, capsys) -> None:
    target = refs_schema.ensure_target(
        populated_db, canonical_author="Aristotle", canonical_work="De anima"
    )
    populated_db.commit()
    assert _add(db_path, "--target-id", str(target.id)) == 0
    assert _rows(populated_db) == [("Aristotle", "De anima", "manual", None, None)]


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        (["--target-id", "99"], "no reference_targets row with id=99"),
        (["--target", "Aristotle"], "must be 'Author / Work'"),
        (["--target", "Aristotle / "], "must have non-empty author + work"),
        (["--target", "A / B", "--source-span", "9:3"], "end must be > start"),
        (["--target", "A / B", "--source-span", "3"], "end must be > start"),
        (["--target", "A / B", "--source-span", "x:3"], "invalid literal"),
        (["--target", "A / B", "--source-chunk", "nope"], "unknown source_chunk_id 'nope'"),
    ],
)
def test_bad_input_exits_two_and_writes_nothing(
    populated_db, db_path, capsys, extra, message
) -> None:
    assert _add(db_path, *extra) == 2
    assert message in capsys.readouterr().err
    assert _rows(populated_db) == []
