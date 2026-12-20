"""0042_xref_emitted_key.py — what a rule emitted, kept apart from what a
verifier made of it (#801).

``refs build --strategy rules`` dedups a candidate against the rows already
in ``cross_references``. Its key included ``reference_type`` and
``target_chunk_id``, and both are verdict columns too: llm-verify retypes a
row, and embed-verify Pass A pins it to the verse it found the quotation in.
After either, the rule's next emission matched nothing and was inserted
again beside the verified row. On the live index that left 579 groups and
1,730 surplus rows (2026-12-19), and every fingerprint change to a shared
rule base class added a wave more.

The two new columns hold the emission and are never written by a verifier:

  emitted_reference_type   the type the rule emitted; NULL = not recorded
  emitted_target_chunk_id  the chunk the rule bound (NULL is a real value:
                           an unbound emission)

``emitted_reference_type`` is NOT NULL in every recorded emission, so it
doubles as the flag: when it is NULL the row's emission is unknown and
``upsert_candidate`` falls back to the live columns, exactly as before.

The backfill records an emission only where the live columns are known to
be it: rows no verifier has touched (``curated_by IS NULL`` and a rule,
Pass B or manual ``source_method``). The rest — 18,521 llm-verified rows
predate ``curated_by`` (migration 0039) and cannot be told apart from the
retyped ones — stay NULL until ``scripts/repair_xref_emitted_keys.py``
re-runs the rules over them. Re-entrant: the column adds are guarded and the
backfill only fills NULLs.
"""

from __future__ import annotations

import sqlite3

_UNTOUCHED_METHODS = ("rule_strong", "rule_weak", "embed_only", "manual")


def apply(conn: sqlite3.Connection) -> int:
    columns = {row[1] for row in conn.execute("PRAGMA table_info(cross_references)")}
    for name in ("emitted_reference_type", "emitted_target_chunk_id"):
        if name not in columns:
            conn.execute(f"ALTER TABLE cross_references ADD COLUMN {name} TEXT")
    cur = conn.execute(
        "UPDATE cross_references "
        "SET emitted_reference_type = reference_type, "
        "    emitted_target_chunk_id = target_chunk_id "
        "WHERE emitted_reference_type IS NULL "
        "  AND curated_by IS NULL "
        f"  AND source_method IN ({','.join('?' * len(_UNTOUCHED_METHODS))})",
        _UNTOUCHED_METHODS,
    )
    return cur.rowcount
