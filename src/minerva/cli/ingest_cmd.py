"""``minerva ingest`` — parse Perseus TEI XML into ``data/chunks.jsonl``.

Three knobs control the work shape:

* **Full vs. partial** — ``--only <id>[,<id>...]`` re-parses just the
  named sources and overlays their chunks onto the existing JSONL by
  corpus (every row for the touched corpora gets replaced). Default
  is to parse everything and overwrite.
* **Sequential vs. parallel** — ``--jobs N`` (default 1) parallelizes
  per-source parsing via :class:`ProcessPoolExecutor`. Each source
  writes a shard JSONL, and the orchestrator merges shards in
  registry order so the final ``chunks.jsonl`` is deterministic
  regardless of worker scheduling.
* **Timing** — ``--timing`` prints per-source and overall wall times
  to stderr; the overall duration is persisted to
  ``meta.timing.ingest.<full|only>``.

Phases 0 + 1b + 2 of the 2026-05-29 ingestion-bottleneck remediation
plan all converge here.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import tempfile
from pathlib import Path

from ..corpus.pipeline import parse_failures, reset_parse_failures
from ..ingest import (
    _merge_dicts_to_jsonl,
    iter_corpus_chunks,
    load_jsonl,
    merge_jsonl,
    write_jsonl,
)
from ..ingest.parallel import concat_shards, parallel_ingest
from ..ingest.registry import (
    INGEST_SOURCES,
    build_iter_corpus_kwargs,
    missing_registered_sources,
)
from ..metrics import store as metrics_store
from ..metrics.ingest_runs import IngestRunLog
from ._shared import (
    DEFAULT_CHUNKS,
    DEFAULT_DB,
    DEFAULT_METRICS_DB,
    Timer,
    fmt_elapsed,
    record_timing,
)


def _only_is_valid(requested: frozenset[str], args: argparse.Namespace) -> bool:
    """Vet an ``--only`` selection, printing why when it is refused."""

    known_ids = {source.id for source in INGEST_SOURCES}
    unknown = requested - known_ids
    if unknown:
        print(
            f"ingest: unknown --only source ids: {sorted(unknown)!r}. "
            f"Known ids: {sorted(known_ids)!r}",
            file=sys.stderr,
        )
        return False
    # merge_jsonl replaces a touched corpus WHOLESALE, so --only must
    # name every source feeding each touched corpus — re-parsing
    # kant_en alone silently drops the German chunks the `kant`
    # source contributes (this deleted 5,307 deu chunks on
    # 2026-06-10 before the guard existed).
    missing = _partial_corpus_selection(requested)
    if not missing or getattr(args, "allow_partial_corpus", False):
        return True
    for corpus, siblings in sorted(missing.items()):
        print(
            f"ingest: --only covers corpus {corpus!r} only partially — "
            f"sibling source(s) {sorted(siblings)!r} are not selected, "
            f"and their chunks would be dropped by the corpus-level "
            f"replace. Add them to --only, or pass "
            f"--allow-partial-corpus to override.",
            file=sys.stderr,
        )
    return False


def _source_paths_ok(
    args: argparse.Namespace,
    only: frozenset[str] | None,
    overrides: dict[str, Path | None],
) -> bool:
    # A registered source whose raw path is missing used to be skipped
    # in silence — a full ingest would then rewrite chunks.jsonl WITHOUT
    # that corpus, and the next `index --reset` wiped it from the DB
    # (the 2026-06 English-Hobbes incident). Vet the paths upfront,
    # before anything is written, and refuse to proceed unless the
    # operator explicitly opts in.
    missing_paths = _missing_source_paths(only, overrides)
    for sid, path in missing_paths:
        print(
            f"ingest: SKIPPED {sid} — source path missing: {path}",
            file=sys.stderr,
        )
    if not missing_paths or getattr(args, "allow_missing_sources", False):
        return True
    print(
        f"ingest: {len(missing_paths)} registered source(s) have no "
        f"data on disk; writing {args.output} without them would "
        f"drop their corpora on the next index. Fix the paths, or "
        f"pass --allow-missing-sources to proceed without them.",
        file=sys.stderr,
    )
    return False


def _sequential_ingest_path(
    args: argparse.Namespace,
    only: frozenset[str] | None,
    overrides: dict[str, Path | None],
    run_log: IngestRunLog,
) -> tuple[int, int, dict[str, int], str, list[str]]:
    """Run the default ``--jobs 1`` path. Same return shape as
    :func:`_parallel_ingest_path`."""

    reset_parse_failures()
    chunks = iter_corpus_chunks(
        only=only,
        per_source_timing=args.timing,
        allow_missing_sources=getattr(args, "allow_missing_sources", False),
        run_log=run_log,
        **overrides,
    )
    if only is None:
        # Full ingest — overwrite ``chunks.jsonl``.
        n, counts = write_jsonl(chunks, args.output)
        return n, n, counts, "wrote", parse_failures()
    # Partial ingest — overlay onto existing JSONL.
    total, touched, counts = merge_jsonl(chunks, args.output)
    failures = parse_failures()
    # A --only run that produced ZERO chunks is almost always a
    # misconfiguration (bad glob, renamed file, wrong subtype):
    # merge_jsonl preserves the stale rows untouched and would
    # otherwise report "merged 0 chunks" + exit 0, so the
    # operator believes the corpus was re-ingested (issue #47).
    # Treat it as a loud failure.
    if touched == 0:
        failures = [
            *failures,
            f"ingest: --only {sorted(only)!r} produced 0 chunks — "
            f"nothing was re-ingested (existing rows left untouched). "
            f"Check the source path/glob and subtype.",
        ]
    return total, touched, counts, "merged", failures


def _report_failures(failures: list[str]) -> None:
    print(
        f"\ningest: {len(failures)} failure(s) — the output contains only "
        f"what parsed successfully:",
        file=sys.stderr,
    )
    for msg in failures:
        print(f"  {msg}", file=sys.stderr)


def cmd_ingest(args: argparse.Namespace) -> int:
    overrides = {
        source.kwarg_name: getattr(args, source.kwarg_name, None) for source in INGEST_SOURCES
    }

    only: frozenset[str] | None = None
    if args.only:
        only = frozenset(s.strip() for s in args.only.split(",") if s.strip())
        if not _only_is_valid(only, args):
            return 2

    if not _source_paths_ok(args, only, overrides):
        return 2

    # One log per invocation, fed by whichever path runs. `--jobs` defaults
    # to 1, so the SEQUENTIAL path is the default — recording only the
    # parallel path would mean the ordinary invocation records nothing.
    run_log = IngestRunLog()

    with Timer() as overall:
        run_path = _parallel_ingest_path if args.jobs > 1 else _sequential_ingest_path
        total, touched, counts, mode, failures = run_path(args, only, overrides, run_log)

    if mode != "aborted":
        print(f"{mode.capitalize()} {touched} chunks into {args.output} (total: {total})")
        for k, v in sorted(counts.items()):
            print(f"  {k}: {v}")

    if args.timing:
        print(f"timing: ingest  {fmt_elapsed(overall.elapsed)}", file=sys.stderr)
    # Persist overall timing so `minerva stats` can surface the last
    # run without re-running with --timing. No-op when the DB doesn't
    # exist yet (fresh checkout, pre-index).
    record_timing(args.db, "ingest", overall.elapsed, mode="only" if only else "full")
    _record_ingest_run(run_log)
    # Persist the --only IngestSource ids so a subsequent
    # ``minerva index --incremental --from-ingest-only`` can pick them
    # up as the scope. No-op when --only wasn't passed (full ingests
    # don't need an incremental rescope) or when the DB is missing.
    _record_ingest_only(args.db, only)

    # Failures must be LOUD. The output above still contains everything
    # that parsed cleanly (partial output beats all-or-nothing for an
    # offline corpus build), but a non-zero exit + stderr summary stops
    # a `make reingest` pipeline from silently indexing a JSONL that is
    # missing files or whole corpora.
    if failures:
        _report_failures(failures)
        return 1
    return 0


def _missing_source_paths(
    only: frozenset[str] | None,
    overrides: dict[str, Path | None],
) -> list[tuple[str, Path | None]]:
    """``(source_id, resolved_path)`` for every selected source whose
    raw data path is absent from disk. Empty list = all present."""

    paths_by_kwarg = build_iter_corpus_kwargs(**overrides)
    return missing_registered_sources(paths_by_kwarg, only=only)


def _partial_corpus_selection(requested: frozenset[str]) -> dict[str, set[str]]:
    """Map corpus → unselected sibling source ids, for every corpus the
    ``--only`` selection touches only partially. Empty dict = safe."""

    from ..ingest.registry import INGEST_ID_TO_CORPUS

    by_corpus: dict[str, set[str]] = {}
    for source in INGEST_SOURCES:
        corpus = INGEST_ID_TO_CORPUS.get(source.id, source.id)
        by_corpus.setdefault(corpus, set()).add(source.id)

    missing: dict[str, set[str]] = {}
    for src_id in requested:
        corpus = INGEST_ID_TO_CORPUS.get(src_id, src_id)
        siblings = by_corpus[corpus] - requested
        if siblings:
            missing[corpus] = siblings
    return missing


def _record_ingest_only(db_path: Path, only: frozenset[str] | None) -> None:
    """Write or clear the most recent ``--only`` argument list in
    ``meta.ingest.only``.

    Partial ingests overwrite the prior value. Full ingests clear it so
    a later ``index --incremental --from-ingest-only`` does not silently
    rescope to a stale corpus set.

    The counterpart reader is
    :func:`minerva.cli.index_cmd._read_ingest_only_meta`, which maps
    IngestSource ids → corpus slugs and scopes ``index --incremental``
    to those corpora.

    No-op when the DB doesn't exist yet (first checkout) or hasn't
    been initialized with a ``meta`` table.
    """

    if not db_path.exists():
        return
    try:
        import sqlite3

        # Raw connect (not store.open_db) on purpose: this only writes a
        # best-effort `meta` hint into a DB that `minerva index` owns.
        # Running schema+migrations here would (a) be the wrong phase —
        # ingest precedes index — and (b) create a schema-only DB if the
        # path hasn't been indexed yet. The OperationalError below
        # handles the not-yet-initialized case as a no-op.
        conn = sqlite3.connect(db_path)
        try:
            if only is None:
                conn.execute("DELETE FROM meta WHERE key='ingest.only'")
            else:
                conn.execute(
                    "INSERT OR REPLACE INTO meta(key, value) VALUES('ingest.only', ?)",
                    (",".join(sorted(only)),),
                )
            conn.commit()
        finally:
            conn.close()
    except sqlite3.OperationalError:
        # Fresh DB without a meta table — silent no-op.
        pass


def _record_ingest_run(run_log) -> None:
    """Persist the run's per-source history, and never fail the ingest over it.

    Same posture as `Recorder` and `PipelineStats`: losing a measurement is
    strictly better than losing the work that produced it.
    """

    rows = run_log.rows()
    if not rows:
        return
    try:
        conn = metrics_store.open_db(DEFAULT_METRICS_DB)
        try:
            metrics_store.write_ingest_runs(conn, rows)
        finally:
            conn.close()
    except (sqlite3.Error, OSError) as exc:
        print(f"ingest: could not record run history ({exc})", file=sys.stderr)


def _parallel_ingest_path(
    args: argparse.Namespace,
    only: frozenset[str] | None,
    overrides: dict[str, Path | None],
    run_log: object | None = None,
) -> tuple[int, int, dict[str, int], str, list[str]]:
    """Run the ``--jobs N`` parallel path.

    Returns ``(total, touched, counts, mode, failures)`` in the same
    shape as the sequential branch so :func:`cmd_ingest` can use the
    same summary print and failure-exit logic. The shard dir is a
    tempdir cleaned up automatically; chunks land in ``args.output``
    either by direct concat (full ingest) or by ``merge_jsonl``
    overlay (``--only``).
    """

    # Decide which sources participate.
    if only is None:
        source_ids = [s.id for s in INGEST_SOURCES]
    else:
        source_ids = [s.id for s in INGEST_SOURCES if s.id in only]
    if not source_ids:
        return 0, 0, {}, "wrote", []

    # Resolve the paths the workers will see. We can't pickle a
    # closure-wrapped IngestSource, but the workers re-resolve by id;
    # they need only the (kwarg_name → path) dict for path lookup.
    paths_by_kwarg = build_iter_corpus_kwargs(**overrides)

    with tempfile.TemporaryDirectory(prefix="minerva-ingest-shards-") as tmp:
        shard_dir = Path(tmp)
        shard_paths, _total, counts, failures_by_source, dropped = parallel_ingest(
            source_ids,
            paths_by_kwarg,
            shard_dir,
            jobs=args.jobs,
            per_source_timing=args.timing,
            run_log=run_log,
        )
        failures = [
            f"ingest:{sid}: {msg}"
            for sid, msgs in sorted(failures_by_source.items())
            for msg in msgs
        ]
        if only is None:
            # Full ingest: a source-level failure means its whole
            # corpus is absent from the shard list — concatenating the
            # survivors would rewrite chunks.jsonl WITHOUT that corpus,
            # and the next `index --reset` would wipe it from the DB.
            # Abort before touching the output; per-FILE failures
            # (recorded but shard present) still write partial output
            # below and exit 1 via the failures summary.
            if dropped:
                print(
                    f"ingest: aborting full write — source(s) "
                    f"{sorted(dropped)!r} failed outright and their corpora "
                    f"would be dropped from {args.output}. The existing "
                    f"output is untouched; fix and re-run (or re-run with "
                    f"--only for just the failed sources).",
                    file=sys.stderr,
                )
                return 0, 0, counts, "aborted", failures
            # Stream shards directly into the final JSONL.
            written = concat_shards(shard_paths, args.output)
            return written, written, counts, "wrote", failures
        # Partial ingest: load shards and overlay onto the existing
        # JSONL by chunk_id. Replays the streaming behavior of
        # ``merge_jsonl`` but pulls chunks from shard files rather than
        # a live parser iterator.
        merged_total, touched, merged_counts = _overlay_shards(shard_paths, args.output)
        return merged_total, touched, merged_counts, "merged", failures


def _overlay_shards(
    shard_paths: list[Path],
    output_path: Path,
) -> tuple[int, int, dict[str, int]]:
    """Overlay every shard's rows onto ``output_path`` at corpus
    granularity — mirroring :func:`~minerva.ingest.merge_jsonl`'s
    semantics so a parallel ``--only`` reingest behaves identically
    to the sequential path.

    Fix A of the 2026-05-30 remediation II plan: the previous
    chunk-id-keyed overlay was wrong for the same reason
    chunk-id-keyed overlay was wrong for sequential ingest — content-
    hashed chunk_ids change when text is cleaned/re-OCR'd, so the
    old-id rows for the touched corpora persisted alongside the
    fresh ones (720 stale Essai chunks survived the 2026-05-29
    re-ingest until merge_jsonl was switched to corpus-level
    semantics; the parallel path was never updated).
    """

    if not output_path.exists():
        # No existing rows to preserve — just cat the shards in.
        n = concat_shards(shard_paths, output_path)
        counts: dict[str, int] = {}
        for shard in shard_paths:
            for obj in load_jsonl(shard):
                k = f"{obj.get('corpus')}/{obj.get('lang')}"
                counts[k] = counts.get(k, 0) + 1
        return n, n, counts

    # Shards are on disk and can be re-read cheaply, so we keep the
    # new batch streaming from disk (no extra RAM) and only carry
    # the dicts list across the second pass. For very large parallel
    # re-ingests (multi-corpus --only), this caps RAM at the size
    # of the touched-corpora set + the new batch needed by the
    # shared merge helper.
    new_batch: list[dict] = []
    touched_corpora: set[str | None] = set()
    for shard in shard_paths:
        for obj in load_jsonl(shard):
            c = obj.get("corpus")
            if c:
                touched_corpora.add(c)
            new_batch.append(obj)
    return _merge_dicts_to_jsonl(new_batch, touched_corpora, output_path)


def register(parent_subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    from ..ingest.registry import default_paths_by_param

    pi = parent_subparsers.add_parser("ingest", help="Parse TEI XML into chunks JSONL.")
    defaults = default_paths_by_param()
    for source in INGEST_SOURCES:
        pi.add_argument(
            source.argparse_flag,
            type=Path,
            default=defaults[source.kwarg_name],
            dest=source.kwarg_name,
            help=source.help or f"Path for {source.id} corpus.",
        )
    pi.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_CHUNKS,
        help="Output JSONL path.",
    )
    pi.add_argument(
        "--only",
        default=None,
        help=(
            "Comma-separated list of IngestSource ids (e.g. "
            "'plato,aristotle' or 'origen_grc'). When set, only those "
            "sources are re-parsed and their chunks REPLACE every "
            "existing row for the same corpus (chunk_ids are content-"
            "hashed, so a cleanup pass changes ids — corpus-level "
            "replace drops the stale ones). Every other corpus is "
            "preserved bit-for-bit. Default is to parse every source "
            "and overwrite the output."
        ),
    )
    pi.add_argument(
        "--allow-missing-sources",
        action="store_true",
        help=(
            "Proceed even when a registered source's raw data path is "
            "missing from disk. Without this flag such a run is refused: "
            "writing chunks.jsonl without a registered corpus means the "
            "next `minerva index` silently drops that corpus from the DB."
        ),
    )
    pi.add_argument(
        "--allow-partial-corpus",
        action="store_true",
        help=(
            "Permit an --only selection that names only SOME of the "
            "sources feeding a corpus. merge_jsonl replaces a touched "
            "corpus wholesale, so the unnamed siblings' chunks are "
            "DROPPED — usually a mistake (this once deleted all German "
            "Kant chunks via --only kant_en). Without this flag such a "
            "selection is rejected."
        ),
    )
    pi.add_argument(
        "--timing",
        action="store_true",
        help=(
            "Print per-source parse times to stderr and persist the "
            "overall wall time to meta.timing.ingest.<full|only> for later "
            "inspection via `minerva stats`."
        ),
    )
    pi.add_argument(
        "--jobs",
        type=int,
        default=1,
        help=(
            "Parse corpus sources in parallel across N worker "
            "processes (default: 1 — sequential). Each worker imports "
            "the registry fresh and parses one IngestSource; the "
            "orchestrator merges per-source shard JSONLs in registry "
            "order so the final output is deterministic. PDF-heavy "
            "sources (Hegel/Kant) hold the most RAM per worker — "
            "start with --jobs 4 on a 16 GB machine."
        ),
    )
    pi.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help=(
            f"DB path used for persisting the timing metadata "
            f"(default: {DEFAULT_DB.name}). Not modified otherwise — "
            f"`minerva index` is what loads chunks into the DB."
        ),
    )
    pi.set_defaults(func=cmd_ingest)
