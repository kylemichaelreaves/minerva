#!/usr/bin/env python3
"""Record the emission of cross-references verified before migration 0042,
then delete the duplicates #801 let a rescan add beside them.

Migration 0042 gave `cross_references` the columns the rules pass now dedups
on: `emitted_reference_type` and `emitted_target_chunk_id`, which hold what
the rule emitted and which no verifier rewrites. It could fill them only
where the live columns are known to be the emission. Every row a verifier
had touched starts unrecorded, because llm-verify may have retyped it and
embed-verify Pass A may have rebound it. Those rows keep deduping on their
live columns, which is #801's bug, until this script runs:

1. `restamp` re-runs today's rules over the chunks those rows sit on. It
   records the emission each row's site (target, form, quoted phrase)
   matches. Pass B's rows (no form, phrase or span) are stamped `alludes`.
2. `merge_duplicates` collapses every group that now shares an emission
   key. It keeps a curator's row first, then the most-verified, then the
   oldest, and it never deletes a curator's row.

A row its rules no longer emit stays unrecorded. That is `refs build
--prune`'s population (#810), and `--prune` leaves unrecorded rows alone,
so run this first.

Dry-run by default: it does all the work in a transaction, prints the
counts, and rolls back. Take a snapshot first:

    scripts/snapshot-db.sh pre-801-emitted-keys
    ./.venv/bin/python scripts/repair_xref_emitted_keys.py
    ./.venv/bin/python scripts/repair_xref_emitted_keys.py --execute

Role: workflow
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from minerva import store
from minerva.refs import emitted_key

_DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "index.sqlite"


def resolve_db_path() -> Path:
    """`$MINERVA_DB` if set, else the repo default. An environment
    variable rather than a `--db` flag, as in `repair_stale_xrefs.py`: a
    CLI argument reaching `sqlite3.connect` fails Sonar's S8706 gate."""

    override = os.environ.get("MINERVA_DB")
    return Path(override) if override else _DEFAULT_DB


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--execute", action="store_true", help="Commit. Without it, roll back.")
    args = ap.parse_args(argv)

    db = resolve_db_path()
    if not db.exists():
        print(f"repair: no database at {db}", file=sys.stderr)
        return 2

    conn = store.open_db(db)  # applies 0042 if it has not run yet
    try:
        unrecorded = conn.execute(
            "SELECT count(*) FROM cross_references WHERE emitted_reference_type IS NULL"
        ).fetchone()[0]
        print(f"{unrecorded} rows with no recorded emission")
        stamp = emitted_key.restamp(conn)
        print(
            f"restamp: {stamp.from_rules} from today's rules, {stamp.from_pass_b} as Pass B; "
            f"{stamp.unmatched} no rule emits any more, {stamp.ambiguous} ambiguous"
        )
        merged = emitted_key.merge_duplicates(conn)
        print(
            f"merge: {merged.groups} duplicate groups, {merged.deleted} rows deleted, "
            f"{merged.conflicting} groups whose verified rows disagreed"
        )
        if args.execute:
            conn.commit()
            print("committed")
        else:
            conn.rollback()
            print("dry run, rolled back: pass --execute to commit")
    finally:
        conn.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
