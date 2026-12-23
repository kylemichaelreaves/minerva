# Operator memory — binding rules

Short, enforceable rules for corpus and database work. Referenced from
[`INGESTION.md`](INGESTION.md). These are not suggestions.

## snapshot-before-destructive-ops

Always snapshot before any operation that mutates `data/index.sqlite` or
that you cannot trivially undo:

```sh
scripts/snapshot-db.sh pre-<short-reason>
```

Writes `data/snapshots/<timestamp>-<reason>/` with copies of `index.sqlite`,
the satellite databases, and `chunks.jsonl` (when present). Required before:

- `minerva index` (especially `--reset`)
- `minerva refs build` with LLM verify
- Manual SQL cleanups on the corpus DB

`MINERVA_DATA_DIR` moves the whole set: `snapshot-db.sh`, every `minerva`
command's default paths and the operator scripts all follow it, so a snapshot
covers the database the next command writes (#1034). That includes
`index --reset`. An explicit `--db`, or `MINERVA_DB` for the scripts that read
it, still wins, and the snapshot does not follow those.

The auto-snapshot inside `cmd_index` is a fallback; the manual snapshot
from pre-flight is the primary recovery point.

Rotation keeps the 5 most recent (`MINERVA_SNAPSHOT_KEEP`) and `rm -rf`s the
rest — ~8.8 GB each, irreversibly. It names every directory it removes, with
its reason tag, before removing it; read that output.

**Protect a snapshot you have written down somewhere.** A baseline cited in an
issue, a PR, or a plan is exactly the kind that a later unrelated run will
evict, because rotation sorts on timestamp and knows nothing about value:

```sh
touch data/snapshots/20260911T201736Z-before-0035/KEEP
```

A protected snapshot is never pruned and does not count against the keep
budget, so protecting one does not silently shorten how far back the rest of
the history reaches. It is also the one way this directory grows without
bound — deliberately, since you named it.

To see what rotation would do without writing anything:

```sh
MINERVA_SNAPSHOT_DRY_RUN=1 scripts/snapshot-db.sh check
```

### Off-site copies

With `MINERVA_SNAPSHOT_REMOTE` set in `.envrc` (see `.envrc.example`), rotation
pushes each snapshot to S3 **before** pruning it: zstd-compressed (~3.7 GB for
the ~11 GB index), with checksums, via `scripts/snapshot-offsite.sh`. If the
push fails, the snapshot is kept locally, named in the output, and rotation
moves on. The bucket (`minerva-snapshots-756678551734`, in
kylereaves.infrastructure) keeps copies for three years. The upload user
cannot delete anything. Design and measurements:
[snapshot-offsite-backup-plan.md](snapshot-offsite-backup-plan.md).

```sh
scripts/snapshot-offsite.sh data/snapshots/<name>   # push one now (e.g. a KEEP baseline)
scripts/snapshot-restore.sh --list                  # what is off-site
scripts/snapshot-restore.sh <name>                  # → data/snapshots/<name>/, verified
```

A restore takes ~3 min (download, decompress, checksums), plus ~2.5 min for the
default `PRAGMA quick_check`. It never writes `data/index.sqlite`. To promote
the restored copy, stop the server and copy it over by hand.

**Encryption (#964).** With `MINERVA_SNAPSHOT_AGE_RECIPIENT` set, every file is
`age`-encrypted after compression, so the provider cannot read
`conversations.sqlite`. The private key is in the operator's password manager,
never in the repo or `.envrc`. Restore asks for it before downloading and
checks it against the copy's recipient:

```sh
op read 'op://<vault>/<item>/<field>' | scripts/snapshot-restore.sh <name>
op document get <title> | scripts/snapshot-restore.sh <name>   # key stored as a document
scripts/snapshot-restore.sh <name>        # or paste it at the hidden prompt
```

Lose the private key and every encrypted copy is unreadable. Copies pushed
before encryption was turned on stay plaintext until they expire.

**Staleness (#966).** Each real `snapshot-db.sh` run ends by checking when the
newest complete copy was uploaded, and warns past `MINERVA_SNAPSHOT_STALE_DAYS`
(default 90). Uploads only happen when rotation prunes, so after a quiet
spell the fix is to push the snapshot just taken. The command is in the
warning. A listing failure (expired key, network) warns too. Neither stops the
snapshot.

**Switched off by accident (#969).** Once that check has found a complete copy,
`data/snapshots/.offsite-remote` records the remote's name. If
`MINERVA_SNAPSHOT_REMOTE` later goes missing, every run warns until you restore
it. Delete the file to stop off-site copies on purpose.

## never-cp-a-sqlite-database

Copy a database with `sqlite3 <src> ".backup '<dst>'"` (or `VACUUM INTO`).
Never `cp`.

`index.sqlite` and `metrics.sqlite` both run in WAL mode, where committed
rows live in the `-wal` sibling until a checkpoint folds them into the main
file. `cp` of the main file alone produces a **readable database that is
silently short** — measured, a copy of a 5,000-row WAL database opened with
zero rows and no error. If a writer is mid-transaction you instead get
`database disk image is malformed`, which at least fails loudly. The quiet
outcome is the dangerous one, and it is intermittent: the same `cp` succeeds
whenever a checkpoint happens to have just run, so "it worked last time"
proves nothing.

```sh
# wrong — silently short
cp data/metrics.sqlite /tmp/look.sqlite

# right
sqlite3 data/metrics.sqlite ".backup '/tmp/look.sqlite'"
```

`conversations.sqlite`, `translations.sqlite` and `concept_cache.sqlite` are
`journal_mode=delete` today and would survive a `cp` — verify with
`sqlite3 <db> "PRAGMA journal_mode"` rather than assuming, since #630 moved
`metrics.sqlite` without anything announcing it. Using `.backup` for all of
them is the rule because it is correct for both modes.

## reingest-wipes-lemmas

`minerva index` rebuilds chunk rows. The `chunk_lemmas` table is tied
to chunk IDs.

Since Phase 1d (2026-05-29), `cmd_index` snapshots the live DB to
`.bak.pre-index` and restores `chunk_lemmas` afterwards — so a
**content-stable** re-index preserves every lemma keyed by a surviving
chunk_id; an orphan sweep drops rows whose chunk_id changed (i.e. text
changed). When a splitter update alters every chunk_id in a corpus
(re-OCR, re-clean), the post-index re-lemmatize is essentially a
fresh pass for the affected chunks only.

After every `minerva index`:

```sh
.venv/bin/minerva terms lemmatize --lang <lang>   # repeat per language tier
```

`terms lemmatize` is incremental — chunks already in `chunk_lemmas`
are skipped, so a content-stable re-ingest's lemmatize is a few
seconds, not hours. Pass `--all` only to force a full re-pass after
swapping the lemmatizer backend (e.g., Stanza → LatinCy).

## reingest-wipes-cross-references

Cross-reference rows used to be wiped on re-ingest. Migration 0013 plus
the shadow-address rebind in `store.py` preserves verified xrefs across
re-ingest **when chunk IDs stay stable**.

A citation follows its text to a new chunk id (`store/moved_chunks.py`,
#1054, #1059), with `index --incremental` and `index --reset` alike. The text
must be unchanged: a whole chunk under a new id, or a part of one, such as a
footnote, that is now a chunk of its own. A corrected section label or a split
note costs no verdicts.

Snapshot discipline is still mandatory: if a splitter change alters the
*text* of a chunk, rebind cannot recover its xrefs. `refs build` finds
them again as new, unjudged rows. See
`transactional-preview-for-multistatement-sql` before bulk SQL fixes.

## reingest-wipes-the-term-glossary

`index --reset` used to destroy all five `terms*` tables outright — they
were in neither the snapshot probe nor the restore list (#192). Since
that fix, `cmd_index` restores them **after** `insert_chunks`, rebinding
`edition_id` / `translation_id` through natural keys (author + title +
edition name / translator name) rather than copying the surrogate ids,
which a `--reset` reshuffles (#193).

Two consequences for operators:

- A DB carrying nothing but curated terms now triggers the pre-index
  snapshot on its own; it no longer needs xrefs/lemmas/embeddings to be
  backed up.
- Occurrences are dropped when their chunk's text changed (the stored
  character offsets no longer address anything) or when their edition
  left the corpus. Both are reported with counts on stderr. Re-run
  `minerva terms import data/glossary/<file>.yaml` to re-find them —
  the terms themselves (the curator prose) survive either way.

## reingest-wipes-the-rules-scan-cache

`refs_scan_state` is the skip cache for `refs build --strategy rules`:
one row per chunk already scanned, with the `text_hash` and the
`rules_hash` it was scanned at. `index --reset` used to discard all of
it — 428,606 markers — for
the same reason the glossary was lost, absence from the snapshot probe
and the restore list (#288). Since that fix it is snapshotted and
restored like `chunk_lemmas`, and stderr reports how many markers came
back.

What this means in practice: after a **content-stable** `--reset`, the
next `refs build --strategy rules` skips the corpus instead of
re-scanning it. That is a cost saving only — rescanning was always
idempotent — but the pass it saves is a full-corpus one.

Three things still invalidate a marker, all deliberately:

- Its chunk did not come back (the text changed enough to change the
  content-hashed `chunk_id`). The end-of-index orphan sweep drops it and
  says so (#264).
- Its chunk came back with the same id but different text — possible
  because `chunk_id` hashes only `text[:120]` (#285). The `text_hash`
  comparison in the skip predicate catches this one, so the chunk is
  re-scanned.
- The **rules** changed rather than the text. `rules_hash` is a
  fingerprint of the compiled rule set for the chunk's author, compared
  alongside `text_hash` (#287). Invalidation is per author, so a Renan
  edit re-scans Renan's ~20K chunks and leaves the other 408K markers
  alone — the distinction that makes this worth more than the
  `--rescan-all` it replaces.

  The fingerprint covers rule fields, class-level config and the module
  constants a rule reads (#287), plus the logic of every method the rule
  can reach (#304) — hashed from the AST, so a reformat or a rewritten
  docstring moves nothing. `--rescan-all` is no longer needed for any
  rules edit; it stays as the escape hatch for a fingerprint that is
  itself wrong. `refs/rules/fingerprint.py` states what goes in.

  Markers written before #287 carry `rules_hash IS NULL`, which
  compares unequal to every fingerprint — one rescan per author, then it
  settles. Same for a marker restored from a `.bak.pre-index` snapshot
  taken before migration 0028.

## transactional-preview-for-multistatement-sql

For any multi-statement cleanup on `index.sqlite`:

```sql
BEGIN;
-- your UPDATE/DELETE statements
SELECT ... AS verify;
ROLLBACK;
```

Inspect `verify` in the output. Only after it looks right, re-run with
`COMMIT` (or run the same statements outside a rolled-back transaction).

Never commit a bulk xref or chunk cleanup without a preview pass.

## Related pitfalls (see INGESTION.md)

- **LLM verify retries:** `llm.py` retries transient failures; re-run
  `refs build --strategy llm-verify` — idempotence skips rows already
  containing `llm` in `source_method`.
- **Chunk-id stability:** Do not change existing splitter hashing when
  adding a new author; only add new splitter modules.
