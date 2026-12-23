"""0046_xref_autoincrement.py — never reuse a citation's id (#1055).

``cross_references.id`` was ``INTEGER PRIMARY KEY``, so SQLite gave a new row
``max(id) + 1``. When a rules window deleted the newest rows, their ids went to
the next rows inserted. ``refs build --strategy llm-verify --after-id <the
snapshot's max(id)>`` then skipped those, and a comparison with the snapshot by
id alone read two citations as one that changed.

``AUTOINCREMENT`` cannot be added to an existing table, so this rebuilds it.
The rest of the definition is the same: 0013's, with the columns 0039, 0042 and
0043 added. Copying the ids also sets the sequence to the highest one in use.
Nothing points at this table, so no other row changes.
"""

from __future__ import annotations

import sqlite3

_CREATE = """
CREATE TABLE cross_references__new (
    id                       INTEGER PRIMARY KEY AUTOINCREMENT,
    source_chunk_id          TEXT NOT NULL REFERENCES chunks(chunk_id),
    source_span_start        INTEGER,
    source_span_end          INTEGER,
    source_form_snapshot     TEXT,
    quoted_phrase            TEXT,
    target_id                INTEGER NOT NULL REFERENCES reference_targets(id),
    target_chunk_id          TEXT REFERENCES chunks(chunk_id) ON DELETE SET NULL,
    target_locator           TEXT,
    target_locator_payload   TEXT,
    target_sort_key          TEXT,
    reference_type           TEXT NOT NULL CHECK (reference_type IN
        ('cites', 'quotes', 'paraphrases', 'alludes',
         'comments_on', 'translates', 'disputes', 'corrects')),
    confidence               REAL NOT NULL DEFAULT 1.0
                             CHECK (confidence BETWEEN 0 AND 1),
    source_method            TEXT NOT NULL DEFAULT 'manual'
                             CHECK (source_method IN
        ('manual', 'rule_strong', 'rule_weak', 'rule+embed',
         'rule+embed+llm', 'embed_only')),
    curator_status           TEXT NOT NULL DEFAULT 'manual'
                             CHECK (curator_status IN
        ('auto', 'approved', 'rejected', 'manual')),
    curator_note             TEXT,
    source_edition_id        INTEGER REFERENCES editions(id) ON DELETE SET NULL,
    source_translation_id    INTEGER REFERENCES translations(id) ON DELETE SET NULL,
    source_sort_key          TEXT,
    source_instance_index    INTEGER CHECK (source_instance_index IS NULL OR source_instance_index >= 1),
    curated_by               TEXT
                             CHECK (curated_by IS NULL OR curated_by IN ('human', 'llm', 'embed')),
    curated_at               TEXT,
    emitted_reference_type   TEXT,
    emitted_target_chunk_id  TEXT,
    judge_model              TEXT,
    UNIQUE (source_edition_id, source_sort_key, source_form_snapshot, source_instance_index),
    CHECK (source_span_start IS NULL OR source_span_end IS NULL OR source_span_end > source_span_start)
)
"""

_COLUMNS = (
    "id, source_chunk_id, source_span_start, source_span_end, source_form_snapshot, "
    "quoted_phrase, target_id, target_chunk_id, target_locator, target_locator_payload, "
    "target_sort_key, reference_type, confidence, source_method, curator_status, "
    "curator_note, source_edition_id, source_translation_id, source_sort_key, "
    "source_instance_index, curated_by, curated_at, emitted_reference_type, "
    "emitted_target_chunk_id, judge_model"
)


def apply(conn: sqlite3.Connection) -> None:
    indexes = [
        row[0]
        for row in conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'index' "
            "AND tbl_name = 'cross_references' AND sql IS NOT NULL"
        )
    ]
    conn.commit()  # the PRAGMAs below do nothing inside a transaction
    fk_prev = conn.execute("PRAGMA foreign_keys").fetchone()[0]
    legacy_prev = conn.execute("PRAGMA legacy_alter_table").fetchone()[0]
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("PRAGMA legacy_alter_table = ON")
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute(_CREATE)
        conn.execute(
            f"INSERT INTO cross_references__new ({_COLUMNS}) "
            f"SELECT {_COLUMNS} FROM cross_references"
        )
        conn.execute("DROP TABLE cross_references")
        conn.execute("ALTER TABLE cross_references__new RENAME TO cross_references")
        for sql in indexes:
            conn.execute(sql)
        bad = conn.execute("PRAGMA foreign_key_check(cross_references)").fetchall()
        if bad:
            raise RuntimeError(f"0046: {len(bad)} citations have a dangling foreign key")
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.execute(f"PRAGMA legacy_alter_table = {legacy_prev}")
        conn.execute(f"PRAGMA foreign_keys = {'ON' if fk_prev else 'OFF'}")
