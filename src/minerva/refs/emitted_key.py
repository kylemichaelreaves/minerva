"""Repair what migration 0042 could not know: the emission of rows a
verifier touched before it, and the duplicates that #801 left beside them.

Migration 0042 records ``emitted_reference_type`` / ``emitted_target_chunk_id``
only for rows whose live columns are known to be the emission. A verified
row's live columns may be the verifier's, so it starts unrecorded. Two
steps fix that, in this order:

1. :func:`restamp` re-runs today's rules over the chunks those rows sit on
   and records the emission each one matches. A row's site is its target,
   form and quoted phrase. The type and the chunk are deliberately left out
   of the match, because they are what a verifier may have rewritten. A row
   Pass B wrote (no form, no phrase, no span) is stamped as Pass B emits:
   ``alludes``, pinned to the chunk it still carries. Pass A never rebinds
   those, because it only reads rows with a quoted phrase.
2. :func:`merge_duplicates` then collapses every group that now shares one
   emission key. These are the rows the old dedup let a rescan add.

A row its rules no longer emit stays unrecorded: that is ``refs build
--prune``'s population (#810), not this one's.
"""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from dataclasses import dataclass

from . import rules as refs_rules
from .schema import find_target_by_author_work


@dataclass(frozen=True)
class RestampStats:
    from_rules: int = 0
    from_pass_b: int = 0
    unmatched: int = 0
    ambiguous: int = 0


@dataclass(frozen=True)
class MergeStats:
    groups: int = 0
    deleted: int = 0
    # Groups whose verified rows disagree on curator_status — two paid
    # verdicts on one citation that came out differently (#746's noise).
    conflicting: int = 0


_Site = tuple[int, str | None, str | None]  # target_id, form, quoted_phrase
_Emission = tuple[str, str | None]  # reference_type, target_chunk_id


def restamp(conn: sqlite3.Connection) -> RestampStats:
    """Record the emission of every unrecorded row that today's rules (or
    Pass B's shape) still account for. Returns what it did."""

    pass_b = conn.execute(
        "UPDATE cross_references "
        "SET emitted_reference_type = 'alludes', emitted_target_chunk_id = target_chunk_id "
        "WHERE emitted_reference_type IS NULL AND source_method <> 'manual' "
        "  AND source_form_snapshot IS NULL AND quoted_phrase IS NULL "
        "  AND source_span_start IS NULL"
    ).rowcount

    pending: dict[str, list[tuple[int, _Site]]] = defaultdict(list)
    for rid, chunk_id, target_id, form, phrase in conn.execute(
        "SELECT id, source_chunk_id, target_id, source_form_snapshot, quoted_phrase "
        "FROM cross_references "
        "WHERE emitted_reference_type IS NULL AND source_method <> 'manual'"
    ):
        pending[chunk_id].append((rid, (target_id, form, phrase)))

    counts = {"from_rules": 0, "unmatched": 0, "ambiguous": 0}
    for chunk_id, rows in pending.items():
        emissions = _emissions_by_site(conn, chunk_id)
        for rid, site in rows:
            found = emissions.get(site, set())
            if len(found) == 1:
                (emission,) = found
                conn.execute(
                    "UPDATE cross_references SET emitted_reference_type = ?, "
                    "emitted_target_chunk_id = ? WHERE id = ?",
                    (*emission, rid),
                )
                counts["from_rules"] += 1
            else:
                counts["ambiguous" if found else "unmatched"] += 1
    return RestampStats(from_pass_b=pass_b, **counts)


def _emissions_by_site(conn: sqlite3.Connection, chunk_id: str) -> dict[_Site, set[_Emission]]:
    row = conn.execute(
        "SELECT chunk_id, author, work, lang, section, text FROM chunks_full WHERE chunk_id = ?",
        (chunk_id,),
    ).fetchone()
    out: dict[_Site, set[_Emission]] = defaultdict(set)
    if row is None or not refs_rules._rules_for_author(row[1]):
        return out
    for cand in refs_rules.apply_rules_to_chunk(refs_rules.ChunkInfo(*row)):
        target = find_target_by_author_work(
            conn, canonical_author=cand.target_author, canonical_work=cand.target_work or "*"
        )
        if target is None:
            continue
        site = (target.id, cand.source_form_snapshot, cand.quoted_phrase)
        out[site].add((cand.reference_type, refs_rules.bind_target_chunk(conn, cand)))
    return out


# Which row of a group survives: a curator's verdict, then the most-verified
# detection, then the oldest. Curator rows are never deleted at all.
_KEEP_ORDER = """
    CASE WHEN curated_by = 'human' OR curator_status IN ('manual', 'approved') THEN 0
         WHEN source_method = 'rule+embed+llm' THEN 1
         WHEN source_method = 'rule+embed' THEN 2
         ELSE 3 END, id
"""


# With no chunk to tell two verses apart, the locator does, as in
# `rules.upsert_candidate` (#1052).
_UNBOUND_LOCATOR = "CASE WHEN emitted_target_chunk_id IS NULL THEN target_locator END"


def merge_duplicates(conn: sqlite3.Connection) -> MergeStats:
    """Delete every row that shares its emission key with a better one."""

    groups = conn.execute(
        "SELECT source_chunk_id, target_id, emitted_reference_type, "
        "       source_form_snapshot, quoted_phrase, emitted_target_chunk_id, "
        f"       {_UNBOUND_LOCATOR} "
        "FROM cross_references WHERE emitted_reference_type IS NOT NULL "
        "GROUP BY 1, 2, 3, 4, 5, 6, 7 HAVING count(*) > 1"
    ).fetchall()
    deleted = conflicting = 0
    for key in groups:
        rows = conn.execute(
            "SELECT id, curator_status, source_method, "
            "       curated_by = 'human' OR curator_status IN ('manual', 'approved') "
            "FROM cross_references "
            "WHERE source_chunk_id = ? AND target_id = ? AND emitted_reference_type = ? "
            "  AND source_form_snapshot IS ? AND quoted_phrase IS ? "
            "  AND emitted_target_chunk_id IS ? "
            f"  AND {_UNBOUND_LOCATOR} IS ? "
            f"ORDER BY {_KEEP_ORDER}",
            tuple(key),
        ).fetchall()
        verdicts = {status for _id, status, method, _cur in rows if "llm" in method}
        conflicting += len(verdicts) > 1
        doomed = [(rid,) for rid, _s, _m, curator in rows[1:] if not curator]
        conn.executemany("DELETE FROM cross_references WHERE id = ?", doomed)
        deleted += len(doomed)
    return MergeStats(groups=len(groups), deleted=deleted, conflicting=conflicting)
