"""Carry citations across a re-index that moves their text to another chunk
(#1054, #1059).

``chunk_id`` hashes the section label along with the text, so correcting a
label gives every chunk under it a new id. The text is the same, so every
verdict on it still holds. :func:`remember` notes what is about to be
deleted, and :func:`repoint` moves the citations of each vanished id onto
the chunk that has its text now.

A chunk can also be split: a footnote that ran on at the end of one becomes
its own. A citation in the part that left follows it, when that part is, word
for word, a new chunk of the same work.

``index --reset`` starts from an empty file, so there the restore step calls
:func:`remember` on the pre-index backup instead.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass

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

# A new chunk shorter than this is not looked for inside an old one. It is
# also how many characters index the new chunks, so that an old text is
# searched once and not once per new chunk.
_SHORTEST_PIECE = 12


def remember(
    conn: sqlite3.Connection,
    where: str = "",
    params: tuple[str, ...] = (),
    *,
    schema: str = "main",
) -> None:
    """Record the chunks a re-index is about to delete: those of
    ``chunks_full`` matching ``where``, or all of them. The text is kept
    only where a citation sits. ``schema`` is the attached database to read
    them from."""

    register_text_hash(conn)
    conn.execute("DROP TABLE IF EXISTS temp._prior_chunks")
    conn.execute(
        f"CREATE TEMP TABLE _prior_chunks AS SELECT {_IDENTITY} FROM {schema}.chunks_full {where}",
        params,
    )
    conn.execute("CREATE UNIQUE INDEX temp._prior_chunks_id ON _prior_chunks(chunk_id)")
    conn.execute("DROP TABLE IF EXISTS temp._prior_cited")
    conn.execute(
        "CREATE TEMP TABLE _prior_cited AS "
        f"SELECT p.*, c.text FROM temp._prior_chunks p JOIN {schema}.chunks c USING (chunk_id) "
        "WHERE p.chunk_id IN (SELECT source_chunk_id FROM main.cross_references "
        "                     WHERE source_form_snapshot IS NOT NULL)"
    )


def repoint(conn: sqlite3.Connection) -> frozenset[str]:
    """Move citations off vanished ids, at either end, and out of chunks
    that were split. Return the ids they moved to. Ends the bookkeeping
    :func:`remember` began."""

    if not conn.execute("SELECT 1 FROM temp.sqlite_master WHERE name = '_prior_chunks'").fetchone():
        return frozenset()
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
    split = _follow_pieces(conn)
    for table in ("_moved_chunks", "_prior_cited", "_prior_chunks"):
        conn.execute(f"DROP TABLE temp.{table}")
    if arrived:
        print(
            f"  cross_references: {moved['source_chunk_id']} by source and "
            f"{moved['target_chunk_id']} by target followed their text to a new chunk id "
            f"({len(arrived)} chunks re-identified)",
            flush=True,
        )
    if split:
        print(f"  cross_references: {len(split)} rows followed a part of their chunk", flush=True)
    return arrived.union(split.values())


@dataclass(frozen=True)
class _Piece:
    """A new chunk that is word for word part of an old one."""

    chunk_id: str
    start: int
    end: int


def _pieces_by_old_chunk(
    conn: sqlite3.Connection, changed: list[sqlite3.Row]
) -> tuple[dict[str, list[_Piece]], dict[str, int]]:
    """The new chunks found inside each old one, and in how many old ones
    each new chunk was found."""

    arrivals = _new_chunks_by_opening(conn)
    pieces: dict[str, list[_Piece]] = {}
    homes: dict[str, int] = defaultdict(int)
    for old_id, author, title, lang, translator, text, _now in changed:
        found = list(_pieces_of(text, arrivals.get((author, title, lang, translator), {})))
        pieces[old_id] = found
        for piece in found:
            homes[piece.chunk_id] += 1
    return pieces, homes


def _only_cover(pieces: list[_Piece], homes: dict[str, int], start: int, end: int) -> _Piece | None:
    """The one piece that covers the span, if it is part of no other old chunk."""

    around = [p for p in pieces if p.start <= start and end <= p.end]
    if len(around) != 1 or homes[around[0].chunk_id] != 1:
        return None
    return around[0]


def _follow_pieces(conn: sqlite3.Connection) -> dict[int, str]:
    """Move each citation whose chunk was split onto the new chunk that is
    the part it sat in. Returns ``{row id: new chunk id}``.

    A citation whose form still reads in its own chunk stays. One is moved
    only when a single new chunk covers it, and that chunk is part of a
    single old one: the same note under two pages cannot be told apart."""

    changed = conn.execute(
        """
        SELECT p.chunk_id, p.author, p.title, p.lang, p.translator, p.text, c.text
        FROM temp._prior_cited p LEFT JOIN chunks c ON c.chunk_id = p.chunk_id
        WHERE p.chunk_id NOT IN (SELECT old_id FROM temp._moved_chunks)
          AND (c.chunk_id IS NULL OR c.text <> p.text)
        """
    ).fetchall()
    if not changed:
        return {}
    pieces, homes = _pieces_by_old_chunk(conn, changed)

    moved: dict[int, str] = {}
    for old_id, *_key, now in changed:
        for row_id, form, start, end in conn.execute(
            "SELECT id, source_form_snapshot, source_span_start, source_span_end "
            "FROM cross_references WHERE source_chunk_id = ? AND source_form_snapshot IS NOT NULL "
            "AND source_span_start IS NOT NULL AND source_span_end IS NOT NULL",
            (old_id,),
        ).fetchall():
            if now is not None and form in now:
                continue
            piece = _only_cover(pieces[old_id], homes, start, end)
            if piece is None:
                continue
            conn.execute(
                "UPDATE cross_references SET source_chunk_id = ?, source_span_start = ?, "
                "source_span_end = ? WHERE id = ?",
                (piece.chunk_id, start - piece.start, end - piece.start, row_id),
            )
            moved[row_id] = piece.chunk_id
    return moved


_Openings = dict[str, list[tuple[str, str]]]


def _new_chunks_by_opening(conn: sqlite3.Connection) -> dict[tuple[str, ...], _Openings]:
    """``{(author, title, lang, translator): {opening: [(id, text)]}}`` of
    the chunks that were not there before, in works a citation sits in."""

    out: dict[tuple[str, ...], _Openings] = defaultdict(lambda: defaultdict(list))
    for chunk_id, author, title, lang, translator, text in conn.execute(
        """
        SELECT chunk_id, author, work, lang, COALESCE(translator, ''), text FROM chunks_full
        WHERE (author, work) IN (SELECT author, title FROM temp._prior_cited)
          AND chunk_id NOT IN (SELECT chunk_id FROM temp._prior_chunks)
        """
    ):
        if len(text) >= _SHORTEST_PIECE:
            opening = text[:_SHORTEST_PIECE]
            out[author, title, lang, translator][opening].append((chunk_id, text))
    return out


def _pieces_of(text: str, openings: _Openings) -> Iterator[_Piece]:
    """The new chunks that are part of ``text``, but not all of it: those
    :func:`repoint` has paired, or declined to."""

    if not openings:
        return
    for at in range(len(text) - _SHORTEST_PIECE + 1):
        for chunk_id, piece in openings.get(text[at : at + _SHORTEST_PIECE], ()):
            if len(piece) < len(text) and text.startswith(piece, at):
                yield _Piece(chunk_id, at, at + len(piece))
