"""`minerva refs build` — auto-detect cross-references via the three-
stage pipeline from the plan.

Strategy dispatch:

* ``--strategy rules`` (Phase 2) — walks the corpus, runs the per-
  author rule modules (``refs.rules.<author>``), inserts candidate
  rows with ``curator_status='auto'``.

* ``--strategy embed-verify`` (Phase 3) — pre-existing rule rows with
  ``quoted_phrase`` are cosine-checked against the target's
  embedding(s); promoted to ``rule+embed`` above threshold, rejected
  below. Plus an embedding-only allusion sweep that emits
  ``source_method='embed_only'`` rows for cross-author similarities
  above ``--allusion-threshold`` (default 0.85) for the pair set in
  :data:`refs.embed_verify.DEFAULT_ALLUSION_PAIRS` (override with
  ``--pair <Source> <Target>``).

* ``--strategy llm-verify`` (Phase 4) — batches pre-existing auto rows
  through an LLM judge (:func:`refs.llm_verify.verify_rows_with_llm`);
  promotes / rejects per verdict under a ``--max-llm-calls`` budget,
  with ``--resume`` picking up from the persisted checkpoint.
  ``--llm-base-url`` overrides go through the same
  ``validate_base_url`` credential-leak guard as ask/chat/serve.

Dedup: every insert goes through :func:`refs.rules.upsert_candidate`,
which blocks re-creation of an existing logical row (same source +
target + source_form + quoted_phrase, and the reference_type and target
chunk the row was *emitted* with, #801) and never overrides a
curator-manual/approved row at the same site.
Re-running is idempotent — the row count stabilizes after the first
pass. A matched row is not left as it was, though: a rule-tier row
nobody has verified follows the rule's current confidence and tier
(#518), and a span that no longer reads its snapshot is moved (#715).
``--refresh-only`` applies that to a whole scope without inserting.
A row a rule fix only re-read (same citation, overlapping span, new form)
is moved onto its new form and keeps its verdict (#1022, #1025).
``--prune`` removes, on the chunks a run scans, the rule rows the rules
no longer emit (#810).
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import defaultdict
from contextlib import closing

from ...llm import LLMBackend
from ...refs import embed_verify as refs_embed_verify
from ...refs import llm_verify as refs_llm_verify
from ...refs import rules as refs_rules
from ..terms._io import _open, _with_db


def _source_method_misused(args: argparse.Namespace) -> str | None:
    """Refuse ``--source-method`` where it could only select nothing."""
    if not getattr(args, "source_method", None):
        return None
    if args.strategy != "llm-verify":
        return f"--source-method applies to --strategy llm-verify only, not {args.strategy}."
    if getattr(args, "rejudge_blind", False):
        return (
            "--source-method cannot narrow --rejudge-blind, which reads only "
            "rows llm-verify already judged (rule+embed+llm)."
        )
    return None


def _flag_misused(args: argparse.Namespace) -> str | None:
    """Name the flag passed with a strategy that does not read it, if any."""
    misuse = _source_method_misused(args)
    if misuse or args.strategy == "rules":
        return misuse
    if getattr(args, "limit", None) is not None:
        # #572: neither verify strategy reads --limit, so it bounded
        # nothing while reading as a cost control.
        return (
            f"--limit applies to --strategy rules only; {args.strategy} never "
            "reads it. Bound an llm-verify run with --max-rows or --max-llm-calls."
        )
    for flag in ("refresh_only", "prune"):
        if getattr(args, flag, False):
            name = "--" + flag.replace("_", "-")
            return f"{name} applies to --strategy rules only, not {args.strategy}."
    return None


def _nothing_in_scope(args: argparse.Namespace) -> str | None:
    """Say why ``--db`` holds nothing for this run to read, if it doesn't.

    A wrong DB or a misspelt author otherwise prints the same clean "0 new
    rows" a correct re-run does (#1032). This asks the DB for chunks rather
    than checking the scanned count afterwards, because scanning 0 is
    legitimate when every chunk is current or the author has no rules.
    """
    if not args.db.exists():
        # Checked first: opening a missing path would create an empty index.
        return f"no index at {args.db} — pass --db."
    sql, params = "SELECT 1 FROM chunks_full", []
    if args.source_author is not None:
        sql, params = f"{sql} WHERE author = ?", [args.source_author]
    with closing(_open(args)) as conn:
        if conn.execute(f"{sql} LIMIT 1", params).fetchone():
            return None
    whose = "" if args.source_author is None else f" for author {args.source_author!r}"
    return f"no chunks{whose} in {args.db} — wrong --db, or a misspelt --source-author?"


def cmd_refs_build(args: argparse.Namespace) -> int:
    refusal = _flag_misused(args) or _nothing_in_scope(args)
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    if args.strategy == "embed-verify":
        return _build_embed_verify(args)
    if args.strategy == "llm-verify":
        return _build_llm_verify(args)
    if args.strategy != "rules":
        print(
            f"strategy {args.strategy!r} not recognized",
            file=sys.stderr,
        )
        return 2
    conn = _open(args)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        _RulesPass(conn, args).run()
    finally:
        conn.close()
    return 0


class _RulesPass:
    """The ``--strategy rules`` pass, and its ``--refresh-only`` mode.

    ``--refresh-only`` (#518, #715) is the live backfill for
    :func:`refs.rules.upsert_candidate`'s refresh: it visits every chunk
    in scope regardless of ``refs_scan_state`` — the cache fingerprints
    the rules, not the insert path, so every affected chunk reads as
    current — refreshes the rows its candidates match, inserts nothing
    (so a rescan cannot add #801's duplicates), and leaves the scan-state
    cache as it found it.
    """

    def __init__(self, conn: sqlite3.Connection, args: argparse.Namespace) -> None:
        self.conn = conn
        self.args = args
        self.refresh_only = bool(getattr(args, "refresh_only", False))
        self.prune = bool(getattr(args, "prune", False))
        self.pruned: dict[str, int] = defaultdict(int)
        self.outcomes: dict[str, int] = defaultdict(int)
        self.n_chunks_scanned = 0
        self.n_candidates = 0
        self.per_source: dict[str, dict[str, int]] = defaultdict(
            lambda: {"chunks": 0, "candidates": 0, "inserted": 0}
        )
        self.per_pair: dict[tuple[str, str], int] = defaultdict(int)
        # Per-author throttling: skip a chunk when the source author has
        # no rule module. The runner returns an empty candidate list for
        # those, but we want the report to show "scanned 0" rather than
        # "scanned N, candidates 0" which is misleading.
        #
        # This used to name Plato, Aristotle and Descartes as examples —
        # wrong by the time #459 found it: all three have real modules, and
        # the wrong example is what let Aristotle's `refs_scan_state` cache
        # sit falsely "current" (hash and rules fingerprint both matching)
        # for 17,095 chunks, silently withholding 58 detectable references
        # that only `--rescan-all` surfaced. Naming specific authors here
        # invites the same drift; check `_rules_for_author` directly.
        self.rules_seen_for: dict[str, bool] = {}
        # Batch the scan-state upserts — record_scan_state issues one
        # executemany per flush rather than one INSERT per chunk.
        self.scan_state_batch: list[refs_rules.ChunkInfo] = []

    def run(self) -> None:
        chunk_iter = refs_rules.iter_chunks_for_rules(
            self.conn,
            source_author=self.args.source_author,
            limit=self.args.limit,
            rescan_all=self.refresh_only or getattr(self.args, "rescan_all", False),
        )
        for chunk in chunk_iter:
            self._scan(chunk)
        self._flush()
        self._report()

    def _has_rules(self, author: str) -> bool:
        if author not in self.rules_seen_for:
            self.rules_seen_for[author] = bool(refs_rules._rules_for_author(author))
        return self.rules_seen_for[author]

    def _scan(self, chunk: refs_rules.ChunkInfo) -> None:
        # Skip chunks whose source author has no rule module — saves
        # a pattern scan on every such chunk. We still
        # record_scan_state for them so the next run skips them at
        # the iterator level instead of re-issuing this check.
        self.scan_state_batch.append(chunk)
        if not self._has_rules(chunk.author):
            return
        self.n_chunks_scanned += 1
        source = self.per_source[chunk.author]
        source["chunks"] += 1
        candidates = refs_rules.apply_rules_to_chunk(chunk)
        self.n_candidates += len(candidates)
        source["candidates"] += len(candidates)
        still_emitted: set[int] = set()
        # Match every candidate before inserting any, so that a row a
        # rule fix only re-read is moved onto its new form instead of
        # sitting beside, or being pruned for, a fresh unjudged copy
        # (#1022, #1025).
        unmatched = [c for c in candidates if not self._upsert(chunk, c, still_emitted, None)]
        if unmatched:
            rekeyed = refs_rules.rekey_chunk(self.conn, chunk.chunk_id, unmatched, still_emitted)
            still_emitted.update(rekeyed.values())
            self.outcomes["rekeyed"] += len(rekeyed)
            unmatched = [c for i, c in enumerate(unmatched) if i not in rekeyed]
        for cand in unmatched:
            self._upsert(chunk, cand, still_emitted, not self.refresh_only)
        if self.prune:
            sites = refs_rules.emitted_sites(self.conn, candidates)
            pruned = refs_rules.prune_chunk(self.conn, chunk.chunk_id, still_emitted, sites)
            for what, n in pruned.items():
                self.pruned[what] += n
        # Commit periodically to bound the transaction size. Every
        # 500 chunks is small enough to surface a hard failure quickly
        # but big enough that we're not paying the fsync cost per row.
        if self.n_chunks_scanned % 500 == 0:
            self._flush()
            if self.args.verbose:
                print(
                    f"  ... {self.n_chunks_scanned} chunks scanned, "
                    f"{self.outcomes['inserted']} inserted, "
                    f"{self.outcomes['refreshed']} refreshed",
                    file=sys.stderr,
                )

    def _upsert(
        self,
        chunk: refs_rules.ChunkInfo,
        cand: refs_rules.Candidate,
        still_emitted: set[int],
        insert: bool | None,
    ) -> bool:
        """Match ``cand`` (and insert it, if ``insert``) and count the
        outcome. ``insert=None`` only matches, and returns False, counting
        nothing, when no row matches: the caller decides what happens to
        the candidate next."""

        outcome, row_id = refs_rules.upsert_candidate(self.conn, cand, insert=bool(insert))
        if outcome == "absent" and insert is None:
            return False
        self.outcomes[outcome] += 1
        if row_id is not None:
            still_emitted.add(row_id)
        if outcome == "inserted":
            self.per_source[chunk.author]["inserted"] += 1
            self.per_pair[(chunk.author, cand.target_author)] += 1
        return True

    def _flush(self) -> None:
        if not self.refresh_only:
            refs_rules.record_scan_state(self.conn, self.scan_state_batch)
        self.scan_state_batch.clear()
        self.conn.commit()

    def _report(self) -> None:
        o = self.outcomes
        mode = "rules refresh-only" if self.refresh_only else "rules build"
        print(
            f"\n{mode} complete: "
            f"scanned {self.n_chunks_scanned} chunks, "
            f"{self.n_candidates} candidates emitted, "
            f"{o['inserted']} new rows, "
            f"{o['refreshed']} refreshed, "
            f"{o['rekeyed']} re-keyed onto a re-read form, "
            f"{o['unchanged'] + o['blocked']} skipped (already present)"
            + (f", {o['absent']} unmatched (not inserted)" if self.refresh_only else "")
        )
        if self.prune:
            p = self.pruned
            print(
                f"pruned {p['deleted']} deleted, {p['rejected']} rejected; "
                f"{p['unrecorded']} rule rows with no recorded emission left alone "
                "(scripts/repair_xref_emitted_keys.py records them)"
            )
        if self.per_source:
            print("\nPer source author:")
            for author in sorted(self.per_source):
                s = self.per_source[author]
                print(
                    f"  {author:14s}  chunks={s['chunks']:5d}  "
                    f"candidates={s['candidates']:5d}  inserted={s['inserted']:5d}"
                )
        if self.per_pair:
            print("\nNew references by (source → target):")
            for (src, tgt), n in sorted(self.per_pair.items(), key=lambda kv: -kv[1]):
                print(f"  {src:14s} → {tgt:18s}  {n}")


def _verify_quoted(
    conn: sqlite3.Connection,
    embedder: refs_embed_verify.embed_mod.Embedder,
    args: argparse.Namespace,
) -> None:
    # PASS A — quoted-phrase verifier. Cheap when there are few
    # quoted rows (Phase 2's rule_weak surface forms don't have
    # quoted_phrase set, so this is typically a small handful of
    # manual / specially-curated rows today). Future quote-extraction
    # rules will populate quoted_phrase more aggressively.
    print("PASS A — verifying quoted-phrase rows ...")
    stats_a = refs_embed_verify.verify_quoted_references(
        conn,
        embedder,
        promote_threshold=args.promote_threshold,
        reject_threshold=args.reject_threshold,
        source_author=args.source_author,
        target_author=args.target_author,
    )
    print(
        f"  examined={stats_a.examined}  "
        f"promoted={stats_a.promoted}  "
        f"rejected={stats_a.rejected}  "
        f"skipped(no_target)={stats_a.skipped_no_target}  "
        f"skipped(no_embedding)={stats_a.skipped_no_embedding}"
    )


def _parse_pairs(raw_pairs: list[str]) -> list[tuple[str, str]] | None:
    """``--pair`` values as (source, target), or None after reporting a
    malformed one."""

    pairs: list[tuple[str, str]] = []
    # Argparse stacks --pair into a list of [src, tgt] pairs.
    for raw in raw_pairs:
        if " " not in raw and "/" not in raw:
            print(
                f"--pair {raw!r}: use 'Source/Target' or 'Source Target' shape",
                file=sys.stderr,
            )
            return None
        sep = "/" if "/" in raw else " "
        src, tgt = (p.strip() for p in raw.split(sep, 1))
        pairs.append((src, tgt))
    return pairs


def _default_pairs(args: argparse.Namespace) -> list[tuple[str, str]]:
    pairs = list(refs_embed_verify.DEFAULT_ALLUSION_PAIRS)
    # Apply the --source-author / --target-author filters to
    # the default pair set so a `--source-author Aquinas`
    # invocation only runs Aquinas pairs.
    if args.source_author:
        pairs = [(s, t) for (s, t) in pairs if s == args.source_author]
    if args.target_author:
        pairs = [(s, t) for (s, t) in pairs if t == args.target_author]
    return pairs


def _sweep_allusions(conn: sqlite3.Connection, args: argparse.Namespace) -> int:
    # PASS B — cross-author allusion sweep. Pair list from the user's
    # --pair flag or the default channel set in refs.embed_verify.
    pairs = _parse_pairs(args.pair) if args.pair else _default_pairs(args)
    if pairs is None:
        return 2
    if not pairs:
        print(
            "no allusion pairs to sweep after filters — try --pair Author/Target",
            file=sys.stderr,
        )
        return 0
    print(f"\nPASS B — allusion sweep across {len(pairs)} channel(s) ...")
    stats_b = refs_embed_verify.find_cross_author_allusions(
        conn,
        pairs=pairs,
        min_cosine=args.allusion_threshold,
        top_k=args.allusion_top_k,
        min_chunk_chars=args.min_chunk_chars,
        verbose=args.verbose,
    )
    print(
        f"  pairs={stats_b.pairs_examined}  "
        f"emitted={stats_b.candidates_emitted}  "
        f"inserted={stats_b.candidates_inserted}  "
        f"skipped(dedup)={stats_b.candidates_skipped_dedup}"
    )
    return 0


@_with_db
def _build_embed_verify(args: argparse.Namespace, conn: sqlite3.Connection) -> int:
    """Phase 3 dispatch: cosine-verify quoted-phrase rows + the
    cross-author allusion sweep. Both passes share an ``Embedder``
    instance — the SentenceTransformer load is ~2 s and we want to
    pay it once."""

    from ... import embed as embed_mod
    from ... import store as store_mod

    conn.execute("PRAGMA foreign_keys = ON")

    if not store_mod.has_embeddings(conn):
        print(
            "no embeddings present — run `minerva embed --lang any` first.",
            file=sys.stderr,
        )
        return 2

    try:
        embedder = embed_mod.Embedder()
    except embed_mod.EmbeddingsUnavailable as exc:
        print(str(exc), file=sys.stderr)
        return 2
    if not args.skip_verify:
        _verify_quoted(conn, embedder, args)
    if not args.skip_allusions:
        return _sweep_allusions(conn, args)
    return 0


def _build_llm_verify(args: argparse.Namespace) -> int:
    """Phase 4 dispatch: LLM-verify auto rows. Defaults to the scope
    confirmed at planning time — skip boilerplate-tied embed_only
    rows + skip rule_strong rows (already 0.92+ from definitional
    conventions). The user can override with the explicit flags."""

    from ... import llm as llm_mod
    from .._shared import validate_base_url

    # Same credential-leak guard as ask/chat/serve: --llm-base-url sends
    # the API key to whatever host is named, so refuse non-trusted hosts
    # unless --unsafe-llm-base-url-host is given. Runs before any DB work.
    validate_base_url(
        argparse.Namespace(
            llm=args.llm_backend,
            llm_base_url=args.llm_base_url,
            unsafe_llm_base_url_host=args.unsafe_llm_base_url_host,
        )
    )

    try:
        backend = llm_mod.make_backend(
            args.llm_backend,
            model=args.llm_model,
            base_url=args.llm_base_url,
            effort=args.llm_effort or refs_llm_verify.LLM_VERIFY_DEFAULT_EFFORT,
        )
    except llm_mod.LLMError as exc:
        print(f"LLM backend init failed: {exc}", file=sys.stderr)
        return 2
    if isinstance(backend, llm_mod.NullBackend):
        print(
            "llm-verify requires a real backend; pass --llm-backend anthropic|openai|ollama",
            file=sys.stderr,
        )
        return 2

    # Opened after the backend so a bad backend never touches the DB.
    with closing(_open(args)) as conn:
        return _run_llm_verify(conn, args, backend)


def _run_llm_verify(conn: sqlite3.Connection, args: argparse.Namespace, backend: LLMBackend) -> int:
    conn.execute("PRAGMA foreign_keys = ON")

    print(
        f"PASS C — LLM verify "
        f"(backend={backend.name}, model={getattr(backend, 'model', '?')}, "
        f"max_llm_calls={args.max_llm_calls}, batch_size={args.batch_size})"
    )

    stats = refs_llm_verify.verify_rows_with_llm(
        conn,
        backend,
        batch_size=args.batch_size,
        max_llm_calls=args.max_llm_calls,
        skip_short_chunks=not args.include_short_chunks,
        skip_strong=not args.include_strong,
        min_confidence=args.min_confidence,
        source_author=args.source_author,
        source_work=getattr(args, "source_work", None),
        target_author=args.target_author,
        verbose=args.verbose,
        sleep_between_calls=args.sleep_between_calls,
        resume=getattr(args, "resume", False),
        rejudge_blind=getattr(args, "rejudge_blind", False),
        max_rows=getattr(args, "max_rows", None),
        after_id=getattr(args, "after_id", None),
        source_methods=getattr(args, "source_method", None),
    )
    print(
        f"\nllm-verify done: "
        f"examined={stats.examined}  "
        f"promoted={stats.promoted}  "
        f"rejected={stats.rejected}  "
        f"unchanged={stats.unchanged}  "
        f"calls={stats.llm_calls}  "
        f"parse_errors={stats.parse_errors}  "
        f"backend_errors={stats.backend_errors}  "
        f"lost_rows={stats.lost_rows}  "
        f"missing_verdicts={stats.missing_verdicts}"
    )
    return 0
