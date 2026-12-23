"""Migration 0046 stops SQLite handing a deleted citation's id to a new one (#1055).

`--after-id <max id>` means "what this window added". A window that deleted
the newest row gave its id to the next insert, which the floor then skipped.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from minerva import store
from minerva.refs import schema as refs_schema


def _add(conn: sqlite3.Connection, form: str) -> int:
    target = refs_schema.ensure_target(
        conn, canonical_author="Aristotle", canonical_work="Nicomachean Ethics"
    )
    return refs_schema.insert_cross_reference(
        conn,
        source_chunk_id="rep-509d",
        target_id=target.id,
        reference_type="disputes",
        target_chunk_id="ne-1097b",
        source_form_snapshot=form,
        confidence=0.9,
        source_method="rule_weak",
        curator_status="auto",
    )


def _shape(conn: sqlite3.Connection) -> dict[str, list[tuple]]:
    shape = {
        name: [tuple(r) for r in conn.execute(f"PRAGMA {name}(cross_references)")]
        for name in ("table_info", "foreign_key_list")
    }
    shape["indexes"] = [
        tuple(r)
        for r in conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'index' "
            "AND tbl_name = 'cross_references' ORDER BY name"
        )
    ]
    return shape


def _rows(conn: sqlite3.Connection) -> list[tuple]:
    return [tuple(r) for r in conn.execute("SELECT * FROM cross_references ORDER BY id")]


@pytest.fixture
def at_0045(populated_db: sqlite3.Connection, db_path: Path) -> sqlite3.Connection:
    """Three citations, the middle one judged, in the table as 0045 left it."""

    conn = populated_db
    for form in ("a", "b", "c"):
        _add(conn, form)
    conn.execute(
        "UPDATE cross_references SET curator_status = 'rejected', curated_by = 'llm', "
        "curator_note = 'why', curated_at = 'then', judge_model = 'm', "
        "emitted_reference_type = 'cites' WHERE source_form_snapshot = 'b'"
    )
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF")
    indexes = [sql for _name, sql in _shape(conn)["indexes"] if sql]
    ddl = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'cross_references'"
    ).fetchone()[0]
    conn.execute("ALTER TABLE cross_references RENAME TO xref_new")
    conn.execute(ddl.replace(" AUTOINCREMENT", ""))
    conn.execute("INSERT INTO cross_references SELECT * FROM xref_new")
    conn.execute("DROP TABLE xref_new")
    for sql in indexes:
        conn.execute(sql)
    conn.execute("DELETE FROM schema_migrations WHERE version = 46")
    conn.commit()
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def test_a_deleted_id_is_not_used_again(at_0045: sqlite3.Connection, db_path: Path) -> None:
    conn = store.open_db(db_path)
    top = conn.execute("SELECT MAX(id) FROM cross_references").fetchone()[0]
    conn.execute("DELETE FROM cross_references WHERE id = ?", (top,))

    assert _add(conn, "d") == top + 1


def test_rows_columns_and_indexes_are_unchanged(at_0045: sqlite3.Connection, db_path: Path) -> None:
    rows, shape = _rows(at_0045), _shape(at_0045)

    conn = store.open_db(db_path)

    assert (
        "AUTOINCREMENT"
        in conn.execute("SELECT sql FROM sqlite_master WHERE name = 'cross_references'").fetchone()[
            0
        ]
    )
    assert _rows(conn) == rows
    assert _shape(conn) == shape
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_checks_still_apply(at_0045: sqlite3.Connection, db_path: Path) -> None:
    conn = store.open_db(db_path)

    for column, bad in (
        ("reference_type", "'mentions'"),
        ("confidence", "2"),
        ("source_method", "'guess'"),
        ("curator_status", "'maybe'"),
        ("curated_by", "'cat'"),
        ("source_instance_index", "0"),
        ("source_span_start", "9, source_span_end = 3"),
    ):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
            conn.execute(f"UPDATE cross_references SET {column} = {bad}")


def test_a_failure_leaves_the_old_table(at_0045: sqlite3.Connection, db_path: Path) -> None:
    """A row whose source chunk is gone fails the foreign-key check."""

    at_0045.execute("PRAGMA foreign_keys = OFF")
    at_0045.execute("UPDATE cross_references SET source_chunk_id = 'gone' WHERE id = 1")
    at_0045.commit()
    rows, shape = _rows(at_0045), _shape(at_0045)

    with pytest.raises(RuntimeError, match="0046"):
        store.open_db(db_path)

    assert (_rows(at_0045), _shape(at_0045)) == (rows, shape)
