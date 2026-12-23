"""Bring ``lemma_counts`` up to date by rebuilding only what changed (#548).

``aggregate.build`` rewrites ~4.5M rows whatever changed: 205s after
lemmatizing 1,176 chunks. ``refresh`` compares each work with what
``lemma_counts_sources`` recorded at the last build and re-derives only the
rows a changed work can reach.

Staleness is read off the index, not passed in by the caller. A lemmatize
pass knows which chunks it processed, but not that ``index --incremental``
deleted or renamed a work since the last rebuild, nor that an earlier pass
was interrupted before it aggregated. The full rebuild used to repair both
as a side effect.

The fingerprint cannot see one thing: a chunk re-lemmatized to the same
number of tokens within the same second as the build that counted it.
``terms aggregate-lemmas`` rebuilds unconditionally.
"""

from __future__ import annotations

import sqlite3
import time
from collections import defaultdict
from collections.abc import Iterable, Iterator
from typing import NamedTuple

from minerva.concordance.aggregate import (
    _bulk_insert,
    build,
    counts_row,
    read_sources,
    write_sources,
)

#: Above this share of the corpus's tokens a full rebuild is the cheaper one.
_FULL_REBUILD_SHARE = 0.25

Key = tuple[str, str, str]  # (lang, lemma, pos)
PerWork = dict[str, int]  # work title -> count


class _Stale(NamedTuple):
    """What a refresh has to touch."""

    titles: set[str]
    authors: set[str]
    #: title -> authors holding it now. A ``work`` row is keyed on the title
    #: alone, so a title with several authors cannot stand in for any of them.
    owners: dict[str, set[str]]


def refresh(conn: sqlite3.Connection, *, verbose: bool = False) -> dict:
    """Update ``lemma_counts``. Returns ``build``'s summary plus ``mode``:
    ``current`` (nothing to do), ``changed`` or ``full``. In ``changed`` mode
    the row counts are the rows rewritten, not the table's size."""

    t0 = time.time()
    current, stored = read_sources(conn), _stored_sources(conn)
    changed = current ^ stored
    if stored and not changed:
        if verbose:
            print("aggregate: lemma_counts is current")
        return _summary("current", 0, 0, 0, t0)

    stale = _stale(changed, current)
    if not stored or _share(stale.titles, current) > _FULL_REBUILD_SHARE:
        return {**build(conn, verbose=verbose), "mode": "full"}

    if verbose:
        print(f"aggregate: refreshing lemma_counts for {len(stale.titles)} changed work(s) …")
    try:
        corpus_n, author_n, work_n = _rebuild_stale(conn, stale)
        write_sources(conn, current)
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    summary = _summary("changed", corpus_n, author_n, work_n, t0)
    if verbose:
        print(
            f"aggregate: done · {summary['total']:,} rows rewritten "
            f"in {summary['elapsed_seconds']:.1f}s"
        )
    return summary


def _summary(mode: str, corpus_n: int, author_n: int, work_n: int, t0: float) -> dict:
    return {
        "corpus": corpus_n,
        "author": author_n,
        "work": work_n,
        "total": corpus_n + author_n + work_n,
        "elapsed_seconds": time.time() - t0,
        "mode": mode,
    }


def _stored_sources(conn: sqlite3.Connection) -> set[tuple]:
    return {
        tuple(r)
        for r in conn.execute(
            "SELECT author, work, lang, chunks, tokens, lemmatized_at FROM lemma_counts_sources"
        )
    }


def _stale(changed: Iterable[tuple], current: Iterable[tuple]) -> _Stale:
    owners: dict[str, set[str]] = defaultdict(set)
    for author, work, *_ in current:
        owners[work].add(author)
    titles = {row[1] for row in changed}
    # Authors come from the changed rows, so one that no longer holds the
    # title is still included. The title's other authors did not change.
    return _Stale(titles, {row[0] for row in changed}, dict(owners))


def _share(titles: set[str], current: Iterable[tuple]) -> float:
    total = stale = 0
    for _author, work, _lang, _chunks, tokens, _at in current:
        total += tokens
        stale += tokens if work in titles else 0
    return stale / total if total else 1.0


def _rebuild_stale(conn: sqlite3.Connection, stale: _Stale) -> tuple[int, int, int]:
    by_corpus: dict[Key, PerWork] = defaultdict(lambda: defaultdict(int))
    by_author: dict[tuple[str, Key], PerWork] = defaultdict(lambda: defaultdict(int))
    langs = [r[0] for r in conn.execute("SELECT DISTINCT lang FROM lemma_counts")]

    # Every key a stale work has now or had at the last build. Nothing
    # outside this set can have changed in any scope.
    keys: set[Key] = set(_stored_work_keys(conn, langs, stale.titles))
    for title in stale.titles:
        for author, key, n in _scan_title(conn, title):
            keys.add(key)
            by_corpus[key][title] += n
            if author in stale.authors:
                by_author[author, key][title] += n
    work_rows = [
        counts_row(key, "work", title, {title: n})
        for key, per_work in by_corpus.items()
        for title, n in per_work.items()
    ]

    _add_untouched_works(conn, stale, keys, by_corpus, by_author)
    _add_shared_titles(conn, stale, keys, by_author)

    _delete_stale(conn, stale, keys, langs)
    corpus_rows = [counts_row(k, "corpus", None, pw) for k, pw in by_corpus.items()]
    author_rows = [counts_row(k, "author", a, pw) for (a, k), pw in by_author.items()]
    for rows in (corpus_rows, author_rows, work_rows):
        _bulk_insert(conn, rows)
    return len(corpus_rows), len(author_rows), len(work_rows)


def _stored_work_keys(
    conn: sqlite3.Connection, langs: list[str], titles: set[str]
) -> Iterator[Key]:
    for lang in langs:
        for title in titles:
            for lemma, pos in conn.execute(
                "SELECT lemma, pos FROM lemma_counts "
                "WHERE lang = ? AND scope_kind = 'work' AND scope_value = ?",
                (lang, title),
            ):
                yield lang, lemma, pos


def _scan_title(
    conn: sqlite3.Connection, title: str, author: str | None = None
) -> Iterator[tuple[str, Key, int]]:
    """Count one title from ``chunk_lemmas``: (author, key, n)."""

    only = " AND cf.author = ?" if author is not None else ""
    for who, lang, lemma, pos, n in conn.execute(
        "SELECT cf.author, COALESCE(cl.lang, cf.lang), cl.lemma, cl.pos, COUNT(*) "
        "FROM chunks_full cf JOIN chunk_lemmas cl ON cl.chunk_id = cf.chunk_id "
        f"WHERE cf.work = ?{only} AND cl.lemma <> '' AND cl.pos <> '' "
        "GROUP BY 1, 2, 3, 4",
        (title,) if author is None else (title, author),
    ):
        yield who, (lang, lemma, pos), n


def _add_untouched_works(
    conn: sqlite3.Connection,
    stale: _Stale,
    keys: set[Key],
    by_corpus: dict[Key, PerWork],
    by_author: dict[tuple[str, Key], PerWork],
) -> None:
    """Add what the works that did not change contribute to ``keys``, read
    from their stored ``work`` rows rather than from 26M lemma rows."""

    # A title held by exactly one stale author: its work row is that author's.
    sole_owner = {
        title: next(iter(who))
        for title, who in stale.owners.items()
        if len(who) == 1 and who <= stale.authors
    }
    for lang in {key[0] for key in keys}:
        for title, lemma, pos, n in conn.execute(
            "SELECT scope_value, lemma, pos, count FROM lemma_counts "
            "WHERE lang = ? AND scope_kind = 'work'",
            (lang,),
        ):
            key = (lang, lemma, pos)
            if key not in keys or title in stale.titles:
                continue
            by_corpus[key][title] += n
            owner = sole_owner.get(title)
            if owner is not None:
                by_author[owner, key][title] += n


def _add_shared_titles(
    conn: sqlite3.Connection,
    stale: _Stale,
    keys: set[Key],
    by_author: dict[tuple[str, Key], PerWork],
) -> None:
    """A stale author's unchanged titles that other authors hold too."""

    for title, who in stale.owners.items():
        if len(who) == 1 or title in stale.titles:
            continue
        for author in who & stale.authors:
            for _author, key, n in _scan_title(conn, title, author):
                if key in keys:
                    by_author[author, key][title] += n


def _delete_stale(
    conn: sqlite3.Connection, stale: _Stale, keys: set[Key], langs: list[str]
) -> None:
    conn.executemany(
        "DELETE FROM lemma_counts WHERE lang = ? AND scope_kind = 'work' AND scope_value = ?",
        [(lang, title) for lang in langs for title in stale.titles],
    )
    conn.executemany(
        "DELETE FROM lemma_counts WHERE lang = ? AND scope_kind = 'corpus' "
        "AND scope_value IS NULL AND lemma = ? AND pos = ?",
        keys,
    )
    for author in stale.authors:
        conn.executemany(
            "DELETE FROM lemma_counts WHERE lang = ? AND scope_kind = 'author' "
            "AND scope_value = ? AND lemma = ? AND pos = ?",
            [(lang, author, lemma, pos) for lang, lemma, pos in keys],
        )
