"""``minerva embed`` — compute and store sentence embeddings.

Incremental by default: only chunks lacking an ``embeddings`` row for
the requested ``--model`` are encoded. ``--all`` forces a full
re-encode (the prior behaviour, retained for model swaps and recovery
from a corrupted embeddings table).

This was the headline win from the 2026-05-29 ingestion-bottleneck
remediation plan (Phase 1a): a content-stable ``make reingest`` used
to re-encode every chunk from scratch (~20 min for 344K chunks across
7 languages) even though almost none of the text actually changed.
With the ``NOT EXISTS`` skip in ``iter_chunks_without_embeddings``
the same reingest encodes only the new-author additions (seconds).
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections.abc import Generator, Iterator
from contextlib import closing

from .. import embed, store
from ._shared import (
    RETRIEVAL_LANG_CHOICES,
    Timer,
    add_common_db_arg,
    fmt_elapsed,
    record_timing,
)


def _row_source(
    conn: sqlite3.Connection, args: argparse.Namespace, lang_filter: str | None
) -> tuple[int, Generator[sqlite3.Row, None, None]]:
    # Pick the row source. Incremental (default) skips chunks already
    # embedded under the same model; ``--all`` re-encodes everything,
    # which is what you want after switching models or rebuilding a
    # corrupted embeddings table.
    if args.all:
        total = store.chunk_count(conn, lang=lang_filter)
        return total, store.iter_chunks(conn, lang=lang_filter)
    total = store.count_chunks_without_embeddings(conn, model=args.model, lang=lang_filter)
    return total, store.iter_chunks_without_embeddings(conn, model=args.model, lang=lang_filter)


def _explain_no_chunks(conn: sqlite3.Connection, lang: str) -> None:
    total_any = store.chunk_count(conn)
    if total_any == 0:
        print("No chunks present. Run `minerva index` first.", file=sys.stderr)
    else:
        print(
            f"No {lang} chunks in the index ({total_any:,} chunks of other languages present).",
            file=sys.stderr,
        )


def _flush(
    conn: sqlite3.Connection,
    embedder: embed.Embedder,
    args: argparse.Namespace,
    slab: list[dict],
    *,
    final: bool,
) -> int:
    if not slab:
        if final:
            # The drain is empty whenever `total` is an exact
            # multiple of `batch` — every row was flushed inside
            # the loop. Returning here without committing loses
            # every row written since the last periodic commit,
            # because nothing else commits and the connection
            # closes on a rolled-back transaction. At batch=64
            # that silently discards up to 9 batches (576
            # chunks); at total==batch it discards the entire
            # run. The cache invalidation `upsert_embeddings`
            # defers to "once at the end" is skipped on the same
            # path, leaving retrieval on a stale matrix.
            conn.commit()
            store.invalidate_embedding_cache(conn)
        return 0
    vectors = embedder.encode(
        [r["text"] for r in slab],
        batch_size=args.encode_batch_size,
    )
    items = list(zip([r["chunk_id"] for r in slab], vectors, strict=True))
    n = store.upsert_embeddings(
        conn,
        model=args.model,
        dim=embedder.dim,
        items=items,
        commit=final,
        invalidate_cache=final,
    )
    return n


def _embed_rows(
    conn: sqlite3.Connection,
    embedder: embed.Embedder,
    args: argparse.Namespace,
    rows: Iterator[dict],
    total: int,
) -> None:
    batch = args.batch_size
    written = 0
    pending: list[dict] = []
    # We commit every ~10 batches rather than every batch — the
    # transactional grouping cuts WAL fsync overhead without risking
    # much rework on a mid-run crash (worst case: ~640 chunks re-encoded
    # at batch=64 × 10). Cache invalidation happens once at the end
    # rather than per batch (the prior code dropped the cached
    # embedding matrix on every upsert, which a long retrieval-serving
    # process would have to rebuild from scratch each time).
    commit_every = 10

    for row in rows:
        pending.append(row)
        if len(pending) >= batch:
            written += _flush(conn, embedder, args, pending, final=False)
            pending = []
            # Periodic commit + progress print so a long run shows
            # forward motion and recovers gracefully from interruption.
            if (written // batch) % commit_every == 0:
                conn.commit()
                print(f"  ... {written}/{total}")
    # Drain anything left in the buffer with a final commit + cache
    # invalidation so the next vector-search request sees the new rows.
    written += _flush(conn, embedder, args, pending, final=True)
    print(f"  ... {written}/{total}")


def cmd_embed(args: argparse.Namespace) -> int:
    with Timer() as t_model_load:
        try:
            embedder = embed.Embedder(args.model)
        except embed.EmbeddingsUnavailable as exc:
            print(str(exc), file=sys.stderr)
            return 2
    if args.timing:
        print(
            f"timing: embed:model-load  {fmt_elapsed(t_model_load.elapsed)}",
            file=sys.stderr,
        )
    t_overall = Timer()
    t_overall.__enter__()
    # `closing` so the four early `return` paths below can't strand the
    # handle — the same defect #227 fixed in the `terms` CLI (#246).
    with closing(store.open_db(args.db)) as conn:
        # `--lang any` is the CLI sentinel for "embed every language".
        # The store helpers expect None to mean unrestricted, so translate
        # at this boundary.
        lang_filter = None if args.lang == "any" else args.lang

        total, row_source = _row_source(conn, args, lang_filter)
        mode_label = "all chunks" if args.all else "missing chunks"
        timing_mode = "all" if args.all else "missing"

        if total == 0:
            t_overall.__exit__(None, None, None)
            if args.all:
                _explain_no_chunks(conn, args.lang)
                return 2
            print(
                f"All chunks already embedded with {args.model}. "
                f"Pass `--all` to force a full re-encode.",
            )
            if args.timing:
                print(f"timing: embed  {fmt_elapsed(t_overall.elapsed)}", file=sys.stderr)
            record_timing(args.db, "embed", t_overall.elapsed, mode=timing_mode)
            return 0

        print(f"Embedding {total} {mode_label} with {args.model} (dim={embedder.dim})...")
        # Closed before the connection: a run cut short leaves it half read,
        # and collecting it later fails on the closed database (#1103).
        with closing(row_source):
            _embed_rows(conn, embedder, args, row_source, total)
        print("Done.")
        t_overall.__exit__(None, None, None)
        if args.timing:
            print(f"timing: embed  {fmt_elapsed(t_overall.elapsed)}", file=sys.stderr)
        record_timing(args.db, "embed", t_overall.elapsed, mode=timing_mode)
        return 0


def register(parent_subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    pe = parent_subparsers.add_parser("embed", help="Compute and store sentence embeddings.")
    add_common_db_arg(pe)
    pe.add_argument(
        "--model",
        default=embed.DEFAULT_MODEL,
        help="Sentence-transformers model name.",
    )
    pe.add_argument(
        "--lang",
        choices=RETRIEVAL_LANG_CHOICES,
        default="any",
        help=(
            "Restrict embedding to one ISO 639-3 language code, or `any` "
            "(default) to embed every language. The choices are driven by "
            "RETRIEVAL_LANG_CHOICES so new corpus languages light up "
            "automatically — the old hardcoded (eng, grc) list silently "
            "made deu/lat/fra/heb/ara unembeddable, and the old `eng` "
            "default repeated the documented silent-English-only bug class."
        ),
    )
    pe.add_argument(
        "--batch-size",
        type=int,
        default=64,
        help=(
            "How many chunk rows to buffer before invoking encode + "
            "upsert. Controls SQLite commit grouping, NOT the inner "
            "sentence-transformers minibatch — use --encode-batch-size "
            "for that."
        ),
    )
    pe.add_argument(
        "--encode-batch-size",
        type=int,
        default=32,
        help=(
            "Sentence-transformers internal batch size for one "
            "`model.encode()` call (default: 32). Raise on a GPU with "
            "headroom; lower if you OOM on CPU."
        ),
    )
    pe.add_argument(
        "--all",
        action="store_true",
        help=(
            "Re-encode every chunk in the language, ignoring existing "
            "embeddings. Use when switching models or recovering from a "
            "corrupted embeddings table — incremental is the default."
        ),
    )
    pe.add_argument(
        "--timing",
        action="store_true",
        help=(
            "Print model-load + overall wall times to stderr. The "
            "overall time is persisted to meta.timing.embed.<all|missing> for "
            "later inspection via `minerva stats`."
        ),
    )
    pe.set_defaults(func=cmd_embed)
