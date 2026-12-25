"""Citation-network dashboard aggregate queries."""

from __future__ import annotations

import sqlite3
from typing import Any

from .constants import SOURCE_AUTHOR
from .filters import parse_filters, status_clause
from .row_utils import short_author


def _corpus_bucket(author: str) -> str:
    from ..author_ordering import AUTHOR_ORDINAL, DEFAULT_AUTHOR_ORDINAL

    if author in (
        "Hebrew Bible", "Septuagint", "New Testament", "Vulgate", "Quran",
        "Luther Bibel 1545", "Luther Bibel 1912", "King James Bible", "Sacy",
    ):
        return "scrip"
    ord_ = AUTHOR_ORDINAL.get(author, DEFAULT_AUTHOR_ORDINAL)
    if ord_ < 500:
        return "class"
    if ord_ < 800:
        return "med"
    if ord_ < 900:
        return "em"
    if ord_ < 9999:
        return "mod"
    return "ext"


# Books of the Bible the heatmap shows, grouped by canonical
# division. Mirrors the wireframe — SBL abbreviations as labels,
# but matched against the full book names that appear in
# ``reference_targets.canonical_work``.
_BIBLE_SECTIONS: tuple[tuple[str, tuple[tuple[str, tuple[str, ...]], ...]], ...] = (
    (
        "Torah",
        (
            ("Gen", ("Genesis",)),
            ("Exod", ("Exodus",)),
            ("Lev", ("Leviticus",)),
            ("Num", ("Numbers",)),
            ("Deut", ("Deuteronomy",)),
        ),
    ),
    (
        "Prophets",
        (
            ("Josh", ("Joshua",)),
            ("Judg", ("Judges",)),
            ("1 Sam", ("1 Samuel",)),
            ("2 Sam", ("2 Samuel",)),
            ("1 Kgs", ("1 Kings",)),
            ("2 Kgs", ("2 Kings",)),
            ("Isa", ("Isaiah",)),
            ("Jer", ("Jeremiah",)),
            ("Ezek", ("Ezekiel",)),
            ("Hos", ("Hosea",)),
            ("Amos", ("Amos",)),
            ("Mic", ("Micah",)),
        ),
    ),
    (
        "Writings",
        (
            ("Ps", ("Psalms",)),
            ("Prov", ("Proverbs",)),
            ("Job", ("Job",)),
            ("Eccl", ("Ecclesiastes",)),
            ("Cant", ("Song of Solomon", "Song of Songs", "Canticles")),
            ("Dan", ("Daniel",)),
            ("Ezra", ("Ezra",)),
            ("Neh", ("Nehemiah",)),
            ("1 Chr", ("1 Chronicles",)),
            ("2 Chr", ("2 Chronicles",)),
        ),
    ),
    (
        "Gospels",
        (
            ("Mt", ("Matthew",)),
            ("Mk", ("Mark",)),
            ("Lk", ("Luke",)),
            ("Jn", ("John",)),
            ("Acts", ("Acts",)),
        ),
    ),
    (
        "Epistles",
        (
            ("Rom", ("Romans",)),
            ("1 Cor", ("1 Corinthians",)),
            ("2 Cor", ("2 Corinthians",)),
            ("Gal", ("Galatians",)),
            ("Eph", ("Ephesians",)),
            ("Phil", ("Philippians",)),
            ("Col", ("Colossians",)),
            ("Heb", ("Hebrews",)),
            ("Jas", ("James",)),
            ("1 Pet", ("1 Peter",)),
            ("1 Jn", ("1 John",)),
        ),
    ),
    (
        "Apoc.",
        (("Rev", ("Revelation",)),),
    ),
)


_SOURCE_METHOD_BUCKETS: tuple[str, ...] = (
    "manual",
    "rule_strong",
    "rule+embed",
    "rule+embed+llm",
    "rule_weak",
)


def _csv_values(query: dict[str, str], key: str) -> list[str]:
    raw = (query.get(key) or "").strip()
    return [s for s in (n.strip() for n in raw.split(",")) if s]


def _slice_filters(query: dict[str, str]) -> tuple[str, list[Any]]:
    from ..author_ordering import AUTHOR_ORDINAL

    # Optional extra filters: comma-separated lists of source authors,
    # corpus buckets, and source_methods. Every clause is opt-in — if
    # the caller omits the param, the corresponding fragment is empty
    # and the WHERE retains its existing shape.
    extra_sql = ""
    extra_params: list[Any] = []

    names = _csv_values(query, "source_author")
    if names:
        extra_sql += (
            f" AND {SOURCE_AUTHOR} IN ({','.join('?' * len(names))})"
        )
        extra_params.extend(names)

    methods = _csv_values(query, "source_method")
    if methods:
        extra_sql += (
            f" AND xr.source_method IN ({','.join('?' * len(methods))})"
        )
        extra_params.extend(methods)

    buckets = set(_csv_values(query, "corpus"))
    if buckets:
        authors_in_buckets = [
            a for a in AUTHOR_ORDINAL if _corpus_bucket(a) in buckets
        ]
        if not authors_in_buckets:
            # Bucket name didn't match any author — return zero rows
            # rather than dropping the filter silently.
            authors_in_buckets = ["__no_such_author__"]
        extra_sql += (
            f" AND {SOURCE_AUTHOR} IN ({','.join('?' * len(authors_in_buckets))})"
        )
        extra_params.extend(authors_in_buckets)
    return extra_sql, extra_params


def _top_pairs_per_author(
    pair_rows: list[tuple[str, str, int, bool]]
) -> list[dict[str, Any]]:
    # Top 5 per author (not 3) because some thinkers' canonical
    # interlocutors don't crack their own top 3 by volume — Hegel's
    # top 3 is Kant/Cicero/KJV, but Heraclitus (49) is #4 and is
    # pedagogically central to the Logic. Top 5 catches the canonical
    # lineage without exploding the arc.
    _per_author_seen: dict[str, int] = {}
    top_pairs_per_author: list[dict[str, Any]] = []
    for s, t, n, isc in pair_rows:
        if isc:
            continue
        if _per_author_seen.get(s, 0) >= 5:
            continue
        _per_author_seen[s] = _per_author_seen.get(s, 0) + 1
        top_pairs_per_author.append(
            {"src": s, "tgt": t, "n": n, "intra_scrip": isc}
        )
    return top_pairs_per_author


def _heat_counts(scrip_rows: list[Any]) -> dict[tuple[str, str], int]:
    """Citations per (source author, book label), over the tracked books."""

    book_labels = {
        alias: label
        for _section, books in _BIBLE_SECTIONS
        for label, aliases in books
        for alias in aliases
    }
    heat_counts: dict[tuple[str, str], int] = {}
    for src_a, book, n in scrip_rows:
        label = book_labels.get(book)
        if label is None:
            continue
        key = (src_a, label)
        heat_counts[key] = heat_counts.get(key, 0) + int(n)
    return heat_counts


def _verification_payload(verif_rows: list[Any]) -> list[dict[str, Any]]:
    verif_totals: dict[str, int] = {}
    verif_breakdown: dict[str, dict[str, int]] = {}
    for src_a, method, n in verif_rows:
        bucket = method if method in _SOURCE_METHOD_BUCKETS else "other"
        verif_totals[src_a] = verif_totals.get(src_a, 0) + int(n)
        verif_breakdown.setdefault(src_a, {})
        verif_breakdown[src_a][bucket] = (
            verif_breakdown[src_a].get(bucket, 0) + int(n)
        )
    top_verif = sorted(
        verif_totals.items(), key=lambda kv: kv[1], reverse=True
    )[:10]
    return [
        {
            "author": a,
            "total": total,
            "parts": {
                m: verif_breakdown[a].get(m, 0) for m in _SOURCE_METHOD_BUCKETS
            },
            "other": verif_breakdown[a].get("other", 0),
        }
        for a, total in top_verif
    ]


def network_summary(
    conn: sqlite3.Connection,
    query: dict[str, str],
) -> dict[str, Any]:
    """``GET /api/network/summary``.

    One-shot payload for the citation-network dashboard. Returns
    the author×author matrix (sparse), top author-pairs, scripture
    citation heatmap, per-author verification-method breakdown,
    and the leaderboard of most-cited works.

    Honours the standard visibility filters
    (``include_rejected`` / ``min_confidence``) so the dashboard
    counts agree with the /refs list at the same filter setting.

    The whole payload is one query roundtrip in practice — five
    aggregate queries against ``cross_references`` joined with
    ``reference_targets`` and ``works`` — designed to fit in
    well under 200 ms on the current index.
    """

    from ..author_ordering import AUTHOR_ORDINAL, author_sort_key

    statuses, min_conf = parse_filters(query)
    status_sql, status_params = status_clause(statuses, min_conf)

    extra_sql, extra_params = _slice_filters(query)

    # 1. Author × author counts (source → target).
    rows = conn.execute(
        f"""
        SELECT {SOURCE_AUTHOR} AS src_author,
               rt.canonical_author AS tgt_author,
               COUNT(*) AS n
        FROM cross_references xr
        JOIN chunks c ON c.chunk_id = xr.source_chunk_id
        LEFT JOIN editions e ON e.id = c.edition_id
        LEFT JOIN translations t ON t.id = c.translation_id
        LEFT JOIN works src_work
               ON src_work.id = COALESCE(e.work_id, t.work_id)
        JOIN reference_targets rt ON rt.id = xr.target_id
        WHERE {status_sql}
          AND {SOURCE_AUTHOR} IS NOT NULL
          AND rt.canonical_author IS NOT NULL
          {extra_sql}
        GROUP BY src_author, rt.canonical_author
        """,
        (*status_params, *extra_params),
    ).fetchall()

    # Matrix axis = in-corpus authors only (those with an explicit
    # AUTHOR_ORDINAL). Out-of-corpus targets (Proudhon, Wagner,
    # Schopenhauer, Smith…) still appear in the top-pairs list and
    # the works leaderboard, but don't get their own row/column —
    # they'd bunch at the right edge without a real ordinal, and
    # render the chronological sort meaningless.
    in_corpus = set(AUTHOR_ORDINAL.keys())
    authors_sorted = sorted(
        [a for a in {r[0] for r in rows} | {r[1] for r in rows} if a in in_corpus],
        key=author_sort_key,
    )
    author_idx = {a: i for i, a in enumerate(authors_sorted)}

    cells: list[tuple[int, int, int]] = []
    pair_rows: list[tuple[str, str, int, bool]] = []
    for src_a, tgt_a, n in rows:
        intra_scrip = (
            _corpus_bucket(src_a) == "scrip" and _corpus_bucket(tgt_a) == "scrip"
        )
        pair_rows.append((src_a, tgt_a, int(n), intra_scrip))
        if src_a in author_idx and tgt_a in author_idx:
            cells.append((author_idx[src_a], author_idx[tgt_a], int(n)))

    authors_payload = [
        {
            "name": a,
            "short": short_author(a),
            "ord": AUTHOR_ORDINAL.get(a, 9999),
            "corpus": _corpus_bucket(a),
        }
        for a in authors_sorted
    ]

    # 2. Top author pairs (three slices, used by the arc panel).
    #
    # a) ``all`` and ``non_scrip`` are volume-ranked. We surface
    #    enough pairs to keep the new modern→Bible edges visible on
    #    the arc even when intra-medieval pairs (Aquinas→Augustine,
    #    Marx→Proudhon) dominate the volumetric leaderboard.
    # b) ``per_author_top`` is a different cut: for each source
    #    author, their top 3 non-intra-scripture outgoing pairs. This
    #    guarantees a canonical-lineage view — Hegel→Heraclitus and
    #    Nietzsche→Heraclitus survive even though their volumes (49,
    #    58) sit just below the volumetric top-30 cutoff. The frontend
    #    arc unions ``non_scrip`` with ``per_author_top`` so both the
    #    "what's heavy?" and the "what's each thinker's top 3?"
    #    perspectives land on screen.
    pair_rows.sort(key=lambda r: r[2], reverse=True)
    top_pairs_all = [
        {"src": s, "tgt": t, "n": n, "intra_scrip": isc}
        for s, t, n, isc in pair_rows[:60]
    ]
    top_pairs_non_scrip = [
        {"src": s, "tgt": t, "n": n, "intra_scrip": isc}
        for s, t, n, isc in pair_rows
        if not isc
    ][:50]
    top_pairs_per_author = _top_pairs_per_author(pair_rows)

    # 3. Scripture heatmap: per (source_author, target_work)
    # counts where target_work is a biblical book the heatmap
    # tracks. Only source authors from Augustine onward are shown.
    scrip_authors = [
        a
        for a in authors_sorted
        if _corpus_bucket(a) in ("med", "em", "mod")
        and AUTHOR_ORDINAL.get(a, 9999) >= 600
    ]
    heat_counts: dict[tuple[str, str], int] = {}
    if scrip_authors:
        # Two book sources, coalesced: ``rt.canonical_work`` (from rule-pass
        # refs that name a specific biblical book, e.g. Hobbes→Matthew) and
        # ``tgt.book`` (from embed-verify Pass B refs that target a
        # specific chunk but emit ``canonical_work='*'``, e.g. Pascal's
        # paraphrases targeting a specific Sacy verse). Without the
        # target-chunk fallback the heatmap silently drops every
        # paraphrase/allusion ref and looks bare for Pascal / Spinoza /
        # any author whose biblical engagement is paraphrastic.
        scrip_rows = conn.execute(
            f"""
            SELECT {SOURCE_AUTHOR} AS src_author,
                   COALESCE(NULLIF(rt.canonical_work, '*'), tgt.book) AS book,
                   COUNT(*) AS n
            FROM cross_references xr
            JOIN chunks c ON c.chunk_id = xr.source_chunk_id
            LEFT JOIN editions e ON e.id = c.edition_id
            LEFT JOIN translations t ON t.id = c.translation_id
            LEFT JOIN works src_work
                   ON src_work.id = COALESCE(e.work_id, t.work_id)
            JOIN reference_targets rt ON rt.id = xr.target_id
            LEFT JOIN chunks tgt ON tgt.chunk_id = xr.target_chunk_id
            WHERE {status_sql}
              AND {SOURCE_AUTHOR} IN ({",".join("?" * len(scrip_authors))})
              AND COALESCE(NULLIF(rt.canonical_work, '*'), tgt.book) IS NOT NULL
              {extra_sql}
            GROUP BY src_author, COALESCE(NULLIF(rt.canonical_work, '*'), tgt.book)
            """,
            (*status_params, *scrip_authors, *extra_params),
        ).fetchall()
        heat_counts = _heat_counts(scrip_rows)

    heatmap_payload = {
        "authors": scrip_authors,
        "sections": [
            {"name": section, "books": [label for label, _ in books]}
            for section, books in _BIBLE_SECTIONS
        ],
        "cells": [
            {"author": a, "book": b, "n": n}
            for (a, b), n in heat_counts.items()
        ],
    }

    # 4. Verification — source_author × source_method counts, then
    # top 10 by total. ``rule+embed`` and ``rule+embed+llm`` are
    # carried verbatim; anything else falls into ``other``.
    verif_rows = conn.execute(
        f"""
        SELECT {SOURCE_AUTHOR} AS src_author,
               xr.source_method AS method,
               COUNT(*) AS n
        FROM cross_references xr
        JOIN chunks c ON c.chunk_id = xr.source_chunk_id
        LEFT JOIN editions e ON e.id = c.edition_id
        LEFT JOIN translations t ON t.id = c.translation_id
        LEFT JOIN works src_work
               ON src_work.id = COALESCE(e.work_id, t.work_id)
        WHERE {status_sql} AND {SOURCE_AUTHOR} IS NOT NULL
          {extra_sql}
        GROUP BY src_author, xr.source_method
        """,
        (*status_params, *extra_params),
    ).fetchall()
    verification_payload = _verification_payload(verif_rows)

    # 5. Top-cited works. Joins the source-side editions/works so the
    # corpus / source_method / source_author filters apply here too —
    # otherwise the leaderboard would ignore the user's filter slice.
    work_rows = conn.execute(
        f"""
        SELECT rt.canonical_author AS author,
               rt.canonical_work AS work,
               COUNT(*) AS n
        FROM cross_references xr
        JOIN reference_targets rt ON rt.id = xr.target_id
        JOIN chunks c ON c.chunk_id = xr.source_chunk_id
        LEFT JOIN editions e ON e.id = c.edition_id
        LEFT JOIN translations t ON t.id = c.translation_id
        LEFT JOIN works src_work
               ON src_work.id = COALESCE(e.work_id, t.work_id)
        WHERE {status_sql}
          AND rt.canonical_author IS NOT NULL
          AND rt.canonical_work IS NOT NULL
          AND rt.canonical_work != '*'
          {extra_sql}
        GROUP BY rt.canonical_author, rt.canonical_work
        ORDER BY n DESC
        LIMIT 30
        """,
        (*status_params, *extra_params),
    ).fetchall()
    top_works = [
        {"work": work, "author": author, "n": int(n)}
        for author, work, n in work_rows
    ]

    # 6. Overall totals (for the header strip). The xref count
    # honors the active filter; the works count is a static corpus
    # statistic and stays constant.
    total_xrefs = conn.execute(
        f"""
        SELECT COUNT(*)
        FROM cross_references xr
        JOIN chunks c ON c.chunk_id = xr.source_chunk_id
        LEFT JOIN editions e ON e.id = c.edition_id
        LEFT JOIN translations t ON t.id = c.translation_id
        LEFT JOIN works src_work
               ON src_work.id = COALESCE(e.work_id, t.work_id)
        WHERE {status_sql}
          {extra_sql}
        """,
        (*status_params, *extra_params),
    ).fetchone()[0]
    total_works = conn.execute("SELECT COUNT(*) FROM works").fetchone()[0]

    apparatus_sources = _apparatus_sources(
        conn, status_sql, status_params, extra_sql, extra_params
    )

    return {
        "totals": {
            "xrefs": int(total_xrefs),
            "authors": len(authors_sorted),
            "works": int(total_works),
        },
        "matrix": {
            "authors": authors_payload,
            "cells": [
                {"r": r, "c": c, "n": n} for r, c, n in cells
            ],
        },
        "top_pairs": {
            "all": top_pairs_all,
            "non_scrip": top_pairs_non_scrip,
            "per_author_top": top_pairs_per_author,
        },
        "scripture_heatmap": heatmap_payload,
        "verification": verification_payload,
        "top_works": top_works,
        "apparatus_sources": apparatus_sources,
    }


def _apparatus_sources(
    conn: sqlite3.Connection,
    status_sql: str,
    status_params: tuple[Any, ...] | list[Any],
    extra_sql: str,
    extra_params: list[Any],
) -> list[dict[str, Any]]:
    """Editors', translators' and transcribers' citations (#710).

    They are credited to that person, which keeps them off the author
    axis — the matrix, arcs and heatmap draw in-corpus authors only — so
    without this list they would be credited and invisible. Each row
    names the person and the author whose work hosts their apparatus.
    """

    rows = conn.execute(
        f"""
        SELECT c.attributed_to, src_work.author, COUNT(*) AS n
        FROM cross_references xr
        JOIN chunks c ON c.chunk_id = xr.source_chunk_id
        LEFT JOIN editions e ON e.id = c.edition_id
        LEFT JOIN translations t ON t.id = c.translation_id
        LEFT JOIN works src_work
               ON src_work.id = COALESCE(e.work_id, t.work_id)
        WHERE {status_sql} AND c.attributed_to IS NOT NULL
          {extra_sql}
        GROUP BY c.attributed_to, src_work.author
        ORDER BY n DESC, c.attributed_to
        """,
        (*status_params, *extra_params),
    ).fetchall()
    return [{"name": name, "host_author": host, "n": int(n)} for name, host, n in rows]
