"""Migration 0042 records what a rule emitted, where that is knowable (#801).

The backfill copies the live ``reference_type`` / ``target_chunk_id`` into
``emitted_*`` only for rows no verifier has touched. A verified row's live
columns may be the verifier's, not the rule's, so it is left unrecorded and
keeps deduping on its live columns until the repair script re-runs its rule.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from minerva import migrations, store
from minerva.refs import schema as refs_schema

# (label, source_method, curated_by) → whether the live columns are known to
# be the emission.
_ROWS = [
    ("rule_strong", "rule_strong", None, True),
    ("rule_weak", "rule_weak", None, True),
    ("embed_only", "embed_only", None, True),
    ("manual", "manual", None, True),
    ("llm_pre_0039", "rule+embed+llm", None, False),
    ("llm", "rule+embed+llm", "llm", False),
    ("embed_rebound", "rule+embed", None, False),
    ("embed_verdict", "rule+embed", "embed", False),
    ("rule_human", "rule_weak", "human", False),
]


def _db_at_0041(populated_db: sqlite3.Connection, db_path: Path) -> dict[str, int]:
    target = refs_schema.ensure_target(
        populated_db, canonical_author="Aristotle", canonical_work="Nicomachean Ethics"
    )
    ids = {}
    for label, method, curated_by, _known in _ROWS:
        rid = refs_schema.insert_cross_reference(
            populated_db,
            source_chunk_id="rep-509d",
            target_id=target.id,
            reference_type="disputes",
            target_chunk_id="ne-1097b",
            source_form_snapshot=label,
            confidence=0.9,
            source_method=method,
            curator_status="auto",
        )
        populated_db.execute(
            "UPDATE cross_references SET curated_by = ? WHERE id = ?", (curated_by, rid)
        )
        ids[label] = rid
    # Rewind exactly one version, as 0033's test explains.
    populated_db.execute("ALTER TABLE cross_references DROP COLUMN emitted_reference_type")
    populated_db.execute("ALTER TABLE cross_references DROP COLUMN emitted_target_chunk_id")
    populated_db.execute("DELETE FROM schema_migrations WHERE version = 42")
    populated_db.commit()
    return ids


def _emitted(conn: sqlite3.Connection, rid: int) -> tuple[str | None, str | None]:
    row = conn.execute(
        "SELECT emitted_reference_type, emitted_target_chunk_id FROM cross_references WHERE id = ?",
        (rid,),
    ).fetchone()
    return tuple(row)


def test_backfills_only_rows_no_verifier_has_touched(
    populated_db: sqlite3.Connection, db_path: Path
) -> None:
    ids = _db_at_0041(populated_db, db_path)
    conn = store.open_db(db_path)  # applies 0042
    try:
        got = {label: _emitted(conn, ids[label]) for label in ids}
    finally:
        conn.close()
    want = {
        label: ("disputes", "ne-1097b") if known else (None, None) for label, _m, _c, known in _ROWS
    }
    assert got == want


def test_is_re_entrant(populated_db: sqlite3.Connection, db_path: Path) -> None:
    ids = _db_at_0041(populated_db, db_path)
    conn = store.open_db(db_path)
    conn.execute("DELETE FROM schema_migrations WHERE version = 42")
    conn.commit()
    conn.close()

    conn = store.open_db(db_path)  # replays 0042 over its own output
    try:
        assert migrations.current_version(conn) >= 42
        assert _emitted(conn, ids["rule_weak"]) == ("disputes", "ne-1097b")
    finally:
        conn.close()
