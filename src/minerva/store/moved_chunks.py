"""Carry citations across a re-index that re-ids a chunk without changing
its text (#1054).

``chunk_id`` hashes the section label along with the text, so correcting a
label gives every chunk under it a new id. The text is the same, so every
verdict on it still holds. :func:`remember` notes what is about to be
deleted, and :func:`repoint` moves the citations of each vanished id onto
the chunk that has its text now.

It sees only what the database held, so ``index --reset``, which starts
from an empty file, carries nothing.
"""

from __future__ import annotations

import sqlite3

from ..sqlite_util import register_text_hash

# What makes two chunks the same text of the same book: the work, the
# language, the translation, and the text. The translation is named by its
# translator: a full index reassigns the ids, and a year can be corrected.
_IDENTITY = (
    "chunk_id, author, work AS title, lang, ord, "
    "COALESCE(translator, '') AS translator, "
    "text_hash(text) AS hash"
)
_KEY = "author, title, lang, translator, hash"

# Texts repeat ("Ibid."), so the n-th vanished copy goes to the n-th new one,
# and only when there are as many of each.
_PAIR = f"PARTITION BY {_KEY}"


def remember(conn: sqlite3.Connection, where: str = "", params: tuple[str, ...] = ()) -> None:
    """Record the chunks a re-index is about to delete: those of
    ``chunks_full`` matching ``where``, or all of them."""

    register_text_hash(conn)
    conn.execute("DROP TABLE IF EXISTS temp._prior_chunks")
    conn.execute(
        f"CREATE TEMP TABLE _prior_chunks AS SELECT {_IDENTITY} FROM chunks_full {where}",
        params,
    )
    conn.execute("CREATE UNIQUE INDEX temp._prior_chunks_id ON _prior_chunks(chunk_id)")


def repoint(conn: sqlite3.Connection) -> frozenset[str]:
    """Move citations off vanished ids, at either end, and return the new
    ids. Ends the bookkeeping :func:`remember` began."""

    conn.execute("DROP TABLE IF EXISTS temp._moved_chunks")
    conn.execute(
        f"""
        CREATE TEMP TABLE _moved_chunks AS
        WITH gone AS (
            SELECT *, ROW_NUMBER() OVER ({_PAIR} ORDER BY ord, chunk_id) AS nth,
                   COUNT(*) OVER ({_PAIR}) AS copies
            FROM temp._prior_chunks
            WHERE chunk_id NOT IN (SELECT chunk_id FROM chunks)
        ),
        arrived AS (
            SELECT {_IDENTITY}
            FROM chunks_full
            WHERE author IN (SELECT author FROM temp._prior_chunks)
              AND chunk_id NOT IN (SELECT chunk_id FROM temp._prior_chunks)
        ),
        fresh AS (
            SELECT *, ROW_NUMBER() OVER ({_PAIR} ORDER BY ord, chunk_id) AS nth,
                   COUNT(*) OVER ({_PAIR}) AS copies
            FROM arrived
        )
        SELECT gone.chunk_id AS old_id, fresh.chunk_id AS new_id
        FROM gone JOIN fresh USING ({_KEY}, nth, copies)
        """
    )
    conn.execute("CREATE UNIQUE INDEX temp._moved_chunks_old ON _moved_chunks(old_id)")
    arrived = frozenset(r[0] for r in conn.execute("SELECT new_id FROM temp._moved_chunks"))

    moved = {}
    # The emitted target moves with the live one: it is half of the key
    # `refs build` finds the row by, and a stale one makes it add a copy.
    for column in ("target_chunk_id", "emitted_target_chunk_id", "source_chunk_id"):
        moved[column] = conn.execute(
            f"UPDATE cross_references SET {column} = "
            f"(SELECT new_id FROM temp._moved_chunks WHERE old_id = {column}) "
            f"WHERE {column} IN (SELECT old_id FROM temp._moved_chunks)"
        ).rowcount
    conn.execute("DROP TABLE temp._moved_chunks")
    conn.execute("DROP TABLE temp._prior_chunks")
    if arrived:
        print(
            f"  cross_references: {moved['source_chunk_id']} by source and "
            f"{moved['target_chunk_id']} by target followed their text to a new chunk id "
            f"({len(arrived)} chunks re-identified)",
            flush=True,
        )
    return arrived
