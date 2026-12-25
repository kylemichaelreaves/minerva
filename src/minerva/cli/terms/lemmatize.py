"""`minerva terms lemmatize` — populate the chunk_lemmas cache.

One row per (chunk, token) for every chunk of a supported language
(``SUPPORTED_LANGUAGES`` in ``lemmatize.py`` — grc, deu, fra, eng, lat,
heb, ara) except editorial apparatus (``block_types.APPARATUS_TYPES``),
which is the translator's or editor's text and so is never counted as
the author's (#674); downstream the glossary importer joins this against
`terms.lemma` to find term occurrences. Designed to be run once per
language after a fresh ingest and then left alone — re-runs skip
chunks already present unless ``--all`` is passed.

The expensive step is loading the spaCy model (~1-2 s for
``de_core_news_sm``) and running it over thousands of chunks (~10 k
tokens/sec). We batch by chunk and commit every N inserts so a Ctrl-C
mid-run doesn't lose all progress.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field

from ...block_types import APPARATUS_TYPES
from ...corpus_registry import CORPORA, corpus_authors
from ...lemmatize import (
    SUPPORTED_LANGUAGES as _SUPPORTED,
)
from ...lemmatize import (
    Lemmatizer,
    Token,
    UnsupportedLanguageError,
    find_alt_script_runs,
    fix_grc_ascii_prefix_confusables,
    is_supported,
    is_valid_lemma,
    mask_runs,
)
from ...metrics import store as metrics_store
from ...metrics.pipeline_stats import PipelineStats, observe_windows
from ...sqlite_util import register_text_hash, text_hash
from .._shared import DEFAULT_METRICS_DB
from ._io import _open

# Commit every N chunk-batches. Bigger = fewer fsyncs; smaller = less
# work lost on interrupt. At 2000 chunks an interrupt costs ~30s of
# work in the worst case — acceptable for the SQLite-throughput
# headroom we get back. See lemmatize-perf-plan memory.
_COMMIT_BATCH = 2000

# Tuple shape matches the INSERT in ``_flush`` — the lemma_fold
# slot was added with migration 0018 so KWIC lookups can seek an
# index led by it (``chunk_lemmas_by_locator`` / ``_by_facet``
# since migration 0036) instead of forcing a scan via
# ``LOWER(lemma) = LOWER(?)``. ``lang`` (migration 0032) is NULL
# for an ordinary same-script token — meaning "this row's
# language is its chunk's language", still true for every row
# this pass writes under ``lang`` itself — and is only ever the
# OTHER language for a cross-script run (#430).
_LemmaRow = tuple[str, int, str, int, int, str, str, str | None, str | None, str | None]


@dataclass
class _InPipe:
    """What the pass holds about chunks the lemmatizer has read but not
    yet returned."""

    lang: str
    # Hashed on the way in and popped on the way out, so this holds
    # only the chunks currently inside the spaCy pipe — keeping the
    # text itself would restore the ~200 MB the streaming cursor was
    # introduced to avoid. ``alt_runs`` is the same shape but
    # holds only the (small) substrings of chunks that actually carry
    # a cross-script run — the vast majority of chunks never appear
    # in it at all.
    hashes: dict[str, str] = field(default_factory=dict)
    alt_runs: dict[str, list[tuple[str, int, int, str]]] = field(default_factory=dict)
    # Lazily constructed — a model load per language, paid only if a
    # cross-script run is actually found, and only once for the
    # whole pass, not once per chunk.
    secondary_lemmatizers: dict[str, Lemmatizer] = field(default_factory=dict)

    def feed(self, rows: Iterable[sqlite3.Row]) -> Iterator[tuple[str, str]]:
        """``(text, chunk_id)`` for the primary model, one row at a time."""

        for row in rows:
            raw = row["text"]
            self.hashes[row["chunk_id"]] = text_hash(raw)
            # #446: repair a glued ASCII prefix (numeral marker or
            # misencoded initial letter) before #430's alt-script
            # detection runs — the words this fixes contain a Greek
            # letter, so they classify as 'greek' and would reach
            # the primary model untouched otherwise.
            if self.lang == "grc":
                raw = fix_grc_ascii_prefix_confusables(raw)
            # #430: find spans whose script doesn't match `lang`
            # BEFORE this chunk's text reaches the primary model —
            # blanking them out is what stops e.g. embedded Latin
            # prose from being tokenized (and mislemmatized) as Greek
            # in the first place, rather than merely fixing up the
            # rows afterward.
            alt_runs = find_alt_script_runs(raw, self.lang)
            if alt_runs:
                self.alt_runs[row["chunk_id"]] = [
                    (alt_lang, start, end, raw[start:end])
                    for alt_lang, start, end in alt_runs
                ]
                text = mask_runs(raw, alt_runs)
            else:
                text = raw
            # The stored text, verbatim (modulo the masking above).
            # This used to yield `unicodedata.normalize("NFC", ...)`,
            # and the offsets that came back indexed *that* string
            # while every consumer slices `chunks.text` — 1,866 rows
            # wrong across 16,032 non-NFC chunks (#311). The
            # normalization is still done, and still has to be, but
            # it belongs to `Lemmatizer`, which maps the offsets
            # back; see `lemmatize._pipeline_text`.
            yield text, row["chunk_id"]

    def secondary_tokens(self, chunk_id: str) -> list[tuple[Token, str]]:
        """Cross-script runs for `chunk_id`, each lemmatized under
        its own alternate-language model and shifted back to the
        chunk's own offsets. Empty for the overwhelming majority of
        chunks, which never entered `alt_runs` at all."""

        out: list[tuple[Token, str]] = []
        for alt_lang, start, _end, substring in self.alt_runs.pop(chunk_id, []):
            secondary = self._secondary_lemmatizer(alt_lang)
            if secondary is None:
                continue
            for tok in secondary.tokens(substring):
                out.append(
                    (
                        Token(
                            surface=tok.surface,
                            start=tok.start + start,
                            end=tok.end + start,
                            lemma=tok.lemma,
                            pos=tok.pos,
                            feats=tok.feats,
                        ),
                        alt_lang,
                    )
                )
        return out

    def _secondary_lemmatizer(self, alt_lang: str) -> Lemmatizer | None:
        secondary = self.secondary_lemmatizers.get(alt_lang)
        if secondary is None:
            try:
                secondary = Lemmatizer(alt_lang)
            except UnsupportedLanguageError:
                # No lemmatizer registered for the alternate
                # language — leave the run unlemmatized rather
                # than fail the whole pass over it.
                return None
            self.secondary_lemmatizers[alt_lang] = secondary
        return secondary


def _lemma_rows(
    chunk_id: str, tokens: Iterable[Token], secondary: list[tuple[Token, str]]
) -> list[_LemmaRow]:
    # Primary tokens carry no explicit lang (NULL — "this
    # chunk's own language"); secondary tokens carry the
    # alternate language they were actually lemmatized under.
    # Merged and sorted by surface offset so token_index still
    # reflects left-to-right reading order across both passes.
    combined = [(tok, None) for tok in tokens] + secondary
    combined.sort(key=lambda pair: pair[0].start)

    # token_index is 0-based within the chunk and survives
    # filtering — we number only valid lemmas so the
    # stored indices stay dense. Original positions in the
    # source text still recover via (surface_start, surface_end).
    valid = [(tok, lang) for tok, lang in combined if is_valid_lemma(tok.lemma)]
    return [
        (
            chunk_id, index,
            tok.surface, tok.start, tok.end,
            tok.lemma, tok.lemma.lower(),
            tok.pos, tok.feats, tok_lang,
        )
        for index, (tok, tok_lang) in enumerate(valid)
    ]


def _load_lemmatizer(lang: str, *, suffix: str = "") -> Lemmatizer | None:
    """Load and announce the model, or report why it can't be loaded."""

    try:
        lm = Lemmatizer(lang)
    except UnsupportedLanguageError as exc:
        print(f"lemmatize: {exc}")
        return None
    print(
        f"lemmatize: backend={getattr(lm, 'backend', '?')} "
        f"model={getattr(lm, 'model', '?')}{suffix}"
    )
    return lm


def _preview(conn: sqlite3.Connection, lang: str, select_sql: str, params: list[object]) -> int:
    # Tokenise the first few chunks just to confirm the model
    # is loadable and produces plausible output — useful when
    # the curator wants to sanity-check before committing to a
    # full pass.
    lm = _load_lemmatizer(lang, suffix=" (dry-run)")
    if lm is None:
        return 1
    sample = conn.execute(select_sql + " LIMIT 3", params).fetchall()
    for ch in sample:
        tokens = list(lm.tokens(ch["text"]))
        preview = ", ".join(
            f"{t.surface}→{t.lemma}" for t in tokens[:8]
        )
        print(f"  {ch['chunk_id']}: {len(tokens)} tokens · {preview}")
    return 0


def _lemmatize_chunks(
    conn: sqlite3.Connection,
    args: argparse.Namespace,
    lm: Lemmatizer,
    cursor: sqlite3.Cursor,
    progress,
) -> PipelineStats:
    """Run every candidate chunk through the model, writing as it goes."""

    inserts: list[_LemmaRow] = []
    # One row per chunk the lemmatizer was run over, written in the
    # same transaction as that chunk's lemmas so an interrupt can
    # never record an attempt whose output was rolled back (#263).
    attempts: list[tuple[str, str, int]] = []
    tokens_total = 0
    chunks_done = 0
    chunks_productive = 0
    in_pipe = _InPipe(args.lang)

    # Durations are recorded per WINDOW of chunks, not per chunk, because
    # `batch_pipe` delegates to spaCy's `nlp.pipe` and the time between
    # two yields is queue drain rather than work. Measured on 400 `lat`
    # chunks: 7 iterations carried 96% of the cost, so a per-chunk p50
    # read 0.115 ms against a true mean of 2.598 ms. Windows partition the
    # stream, so the durations sum to the run and throughput is exact.
    stats = PipelineStats()
    observed = observe_windows(
        lm.batch_pipe(
            in_pipe.feed(cursor), batch_size=args.batch_size, n_process=args.n_process
        ),
        stats,
        lang=args.lang,
        backend=lm.backend,
        model=lm.model,
        window=args.batch_size,
    )
    for tokens, chunk_id in observed:
        rows = _lemma_rows(chunk_id, tokens, in_pipe.secondary_tokens(chunk_id))
        inserts.extend(rows)
        kept = len(rows)
        tokens_total += kept
        # Token counts ARE per chunk and exact — `len` does not care how
        # the work was batched.
        stats.record_tokens(
            lang=args.lang, backend=lm.backend, model=lm.model, tokens=kept
        )
        attempts.append((chunk_id, in_pipe.hashes.pop(chunk_id), kept))
        chunks_done += 1
        chunks_productive += bool(kept)
        progress.update(1)
        progress.set_postfix_str(f"{tokens_total} tokens", refresh=False)
        if chunks_done % _COMMIT_BATCH == 0:
            _flush(conn, inserts, attempts)
            inserts.clear()
            attempts.clear()
    _flush(conn, inserts, attempts)
    progress.close()
    # Attempted and productive reported separately: "done · 679
    # chunks" read as 679 chunks lemmatized when it meant 679 tried,
    # 260 of which produced anything (#263).
    print(
        f"lemmatize: done · {chunks_done} chunks "
        f"({chunks_productive} productive) · {tokens_total} tokens"
    )
    return stats


def cmd_terms_lemmatize(args: argparse.Namespace) -> int:
    """Driver. Builds the list of chunks to process, instantiates the
    lemmatizer once, streams tokens into ``chunk_lemmas`` in batches."""

    lang = args.lang
    if not is_supported(lang):
        # argparse `choices` already rejects unknown codes at parse time;
        # this guards programmatic callers. An unsupported language is an
        # ERROR, not a silent success — a pipeline must not mistake a
        # no-op for a completed lemmatize pass (issue #67).
        print(
            f"lemmatize: language {lang!r} is not supported "
            f"(known: {', '.join(sorted(_SUPPORTED))}).",
            file=sys.stderr,
        )
        return 2

    try:
        authors = _corpora_authors(getattr(args, "corpora", ""))
    except ValueError as exc:
        print(f"lemmatize: {exc}", file=sys.stderr)
        return 2

    conn = _open(args)
    try:
        # Editorial apparatus is the translator's or editor's text, and
        # counting it credits the author with it (#674).
        _purge_apparatus(conn, args, authors)
        where_clause, params = _candidate_filter(conn, args, authors)
        count_sql = "SELECT COUNT(*) FROM chunks_full cf WHERE " + where_clause
        select_sql = (
            "SELECT cf.chunk_id, cf.text FROM chunks_full cf "
            "WHERE " + where_clause + " ORDER BY cf.ord"
        )
        total = conn.execute(count_sql, params).fetchone()[0]
        print(f"lemmatize: {total} chunks to process for lang={lang}")
        if total == 0:
            return _finish_without_candidates(args, conn)

        if args.dry_run:
            return _preview(conn, lang, select_sql, params)

        lm = _load_lemmatizer(lang)
        if lm is None:
            return 1

        # Stream the candidate chunks through `Lemmatizer.batch_pipe`
        # instead of materializing them all up front. On the full
        # deu pass that's ~104 k rows × ~1-2 KB of text per row =
        # ~200 MB held in RAM just to feed the generator. The
        # streaming form starts processing chunk 1 immediately and
        # never holds more than the current spaCy pipe batch in
        # memory. SQLite cursors survive commits issued on the same
        # connection — each Cursor owns its own prepared statement
        # handle and resumes from its row position after the writer
        # finishes. (A second connection would deadlock here because
        # the read cursor's SHARED lock blocks the writer's EXCLUSIVE
        # lock acquisition at commit time.)
        progress = _progress_bar(total=total, lang=lang)
        cursor = conn.execute(select_sql, params)
        stats = _lemmatize_chunks(conn, args, lm, cursor, progress)
        _record_pipeline_stats(stats)

        _rebuild_aggregate(args, conn)
        return 0
    finally:
        conn.close()


_APPARATUS_SLOTS = ", ".join("?" for _ in APPARATUS_TYPES)
_NOT_APPARATUS_SQL = f"(cf.block_type IS NULL OR cf.block_type NOT IN ({_APPARATUS_SLOTS}))"


def _candidate_filter(
    conn: sqlite3.Connection, args: argparse.Namespace, authors: tuple[str, ...]
) -> tuple[str, list[object]]:
    """The WHERE clause, and its parameters, naming the chunks to process.
    `chunks_full` includes edition_id / corpus, so each scope is one term."""

    where: list[str] = ["cf.lang = ?", _NOT_APPARATUS_SQL]
    params: list[object] = [args.lang, *APPARATUS_TYPES]
    if args.edition_id is not None:
        where.append("cf.edition_id = ?")
        params.append(args.edition_id)
    if authors:
        where.append(f"cf.corpus IN ({_slots(authors)})")
        params.extend(authors)
    if not args.all:
        # Skip chunks already ATTEMPTED at their current text — not merely
        # chunks that produced output. Keying this on chunk_lemmas (as it
        # was until #263) meant a chunk yielding no valid lemma wrote no
        # row, was never recorded, and came back as a candidate on every
        # subsequent pass forever: 859 of them across eng/fra/deu/grc. The
        # hash comparison is what catches a chunk whose text changed under
        # a stable chunk_id — see `sqlite_util.text_hash`.
        register_text_hash(conn)
        where.append(
            "NOT EXISTS (SELECT 1 FROM chunk_lemma_state s "
            " WHERE s.chunk_id = cf.chunk_id "
            "   AND s.text_hash = text_hash(cf.text))"
        )
    return " AND ".join(where), params


def _slots(values: tuple[str, ...]) -> str:
    return ", ".join("?" for _ in values)


def _corpora_authors(csv: str) -> tuple[str, ...]:
    """The ``chunks_full.corpus`` values for a CSV of corpus slugs.

    That column holds the lowercased author, not the slug, and for seven
    corpora the two differ (``kjv`` is ``king james bible``): filtering on
    the slug would match nothing and exit 0. An unknown slug raises.
    """

    slugs = [s.strip() for s in (csv or "").split(",") if s.strip()]
    known = {entry.id for entry in CORPORA}
    unknown = sorted(set(slugs) - known)
    if unknown:
        raise ValueError(f"unknown corpus {', '.join(unknown)} (known: {', '.join(sorted(known))})")
    return tuple(dict.fromkeys(a for slug in slugs for a in corpus_authors(slug)))


def _purge_apparatus(
    conn: sqlite3.Connection, args: argparse.Namespace, authors: tuple[str, ...] = ()
) -> int:
    """Delete the lemma rows, and the attempt markers, of every apparatus
    chunk in this pass's scope. Returns the number of rows deleted; a dry
    run deletes nothing.

    The candidate filter alone would only stop *new* rows: lemmatize is
    incremental, so rows written before a chunk was typed as apparatus —
    all 348,868 of them when #674 landed, or any chunk a typing pass
    re-types in place with its ``chunk_id`` unchanged — would stay counted.
    The attempt marker goes too, so a chunk later re-typed back to body
    text is a candidate again rather than hidden by its matching text hash.
    """

    if args.dry_run:
        return 0
    lang, edition_id = args.lang, args.edition_id
    scope = "c.lang = ? AND c.block_type IN (" + _APPARATUS_SLOTS + ")"
    params: list[object] = [lang, *APPARATUS_TYPES]
    if edition_id is not None:
        scope += " AND c.edition_id = ?"
        params.append(edition_id)
    if authors:
        scope += f" AND c.work_id IN (SELECT id FROM works WHERE LOWER(author) IN ({_slots(authors)}))"
        params.extend(authors)
    # Joined through chunk_lemma_state, not chunk_lemmas: every attempted
    # chunk has exactly one state row, so this finds zero-token chunks too
    # and never probes the 26M-row table. The plan scans chunks and seeks
    # the state's primary key — 0.24s on the live index, paid every run.
    ids_sql = (
        "SELECT s.chunk_id FROM chunk_lemma_state s "
        "JOIN chunks c ON c.chunk_id = s.chunk_id WHERE " + scope
    )
    chunk_ids = [r[0] for r in conn.execute(ids_sql, params)]
    if not chunk_ids:
        return 0
    rows = 0
    for chunk_id in chunk_ids:
        rows += conn.execute(
            "DELETE FROM chunk_lemmas WHERE chunk_id = ?", (chunk_id,)
        ).rowcount
        conn.execute("DELETE FROM chunk_lemma_state WHERE chunk_id = ?", (chunk_id,))
    conn.commit()
    print(
        f"lemmatize: purged {rows} rows from {len(chunk_ids)} apparatus chunks "
        f"for lang={lang}"
    )
    return rows


def _finish_without_candidates(args: argparse.Namespace, conn: sqlite3.Connection) -> int:
    """Nothing left to lemmatize, but the leaderboard can still be behind: a
    purge, a deleted work, or an earlier pass interrupted before it
    aggregated. Finding that out costs about two seconds."""

    if not args.dry_run:
        _rebuild_aggregate(args, conn)
    return 0


def _rebuild_aggregate(args: argparse.Namespace, conn: sqlite3.Connection) -> None:
    """Bring the concordance aggregate up to date — the only consumer of
    chunk_lemmas at read time. Skipping this would leave the leaderboard
    stale until the next manual ``aggregate-lemmas`` run.

    Rebuilds the works that changed since the last build, not the table
    (#548): a full rebuild costs 140-205s however few chunks were touched.
    """

    if getattr(args, "skip_aggregate", False):
        return
    from ...concordance import aggregate_refresh

    summary = aggregate_refresh.refresh(conn, verbose=True)
    print(
        f"aggregate-lemmas: {summary['total']:,} rows in "
        f"{summary['elapsed_seconds']:.1f}s"
    )


def _record_pipeline_stats(stats) -> None:
    """Persist the run's distributions, and never fail the run over it.

    Same posture as `Recorder`: losing a measurement is strictly better than
    losing the work that produced it. A machine that has only ever run the
    CLI may have no metrics database at all, and creating one is fine —
    refusing to lemmatize because metrics could not be written is not.
    """

    rows = stats.rows(at=time.time(), pipeline="lemmatize")
    if not rows:
        return
    try:
        conn = metrics_store.open_db(DEFAULT_METRICS_DB)
        try:
            metrics_store.write_pipeline_rows(conn, rows)
        finally:
            conn.close()
    except (sqlite3.Error, OSError) as exc:
        print(f"lemmatize: could not record pipeline stats ({exc})", file=sys.stderr)


def _progress_bar(*, total: int, lang: str):
    """Return a tqdm-compatible progress handle, gracefully degrading
    to a no-op when stdout isn't a TTY (CI logs, piped output) or when
    tqdm isn't importable. tqdm is a transitive dep via Stanza so
    `import tqdm` succeeds on any install with `[lemma]`; the
    fallback keeps the CLI usable on a no-extras install too."""

    if not sys.stdout.isatty():
        return _NoOpProgress(total=total)
    try:
        from tqdm import tqdm
    except ImportError:
        return _NoOpProgress(total=total)
    return tqdm(
        total=total,
        desc=f"lemmatize {lang}",
        unit="chunk",
        # ASCII-only so the bar renders cleanly in any terminal,
        # including the basic line-buffered ones used by CI.
        ascii=True,
        # Sub-second refresh would burn CPU on a fast pass; once per
        # chunk-batch is plenty of feedback for a multi-minute run.
        mininterval=0.5,
    )


class _NoOpProgress:
    """Drop-in for tqdm when no TTY is available. Keeps the call sites
    identical and prevents `--report json` consumers from seeing
    bar fragments in their stdout."""

    def __init__(self, *, total: int) -> None:
        self._total = total
        self._done = 0
        # Periodically write a plain `N/total` line so a non-TTY run
        # (`make lemmatize | tee log`) still records progress.
        self._next_milestone = max(total // 20, 1)

    def update(self, n: int = 1) -> None:
        self._done += n
        if self._done >= self._next_milestone:
            print(f"  {self._done}/{self._total} chunks")
            self._next_milestone += max(self._total // 20, 1)

    def set_postfix_str(self, _s: str, refresh: bool = True) -> None:
        del refresh

    def close(self) -> None:
        """Nothing to release: progress is plain printed lines, not a bar."""


def _flush(
    conn: sqlite3.Connection,
    rows: list[
        tuple[str, int, str, int, int, str, str, str | None, str | None, str | None]
    ],
    attempts: list[tuple[str, str, int]],
) -> None:
    """Delete each attempted chunk's prior lemmas, then bulk-insert the
    accumulated rows — one transaction for both.

    THE DELETE IS NOT OPTIONAL (#284). `INSERT OR REPLACE` is keyed on
    (chunk_id, token_index), so overwriting alone leaves indices
    ``N..M-1`` behind whenever a re-pass yields FEWER tokens than the
    pass before it — rows carrying the *previous* tokenization's
    surface offsets, indistinguishable from current output. Their
    ``surface_start``/``surface_end`` address text that has moved, so
    the concordance and the Reader's KWIC view highlight the wrong span
    and ``lemma_counts`` over-counts. The docstring here used to call
    this a trade-off ("a partial earlier run isn't preserved across a
    re-pass") and had it exactly backwards: the earlier run's surplus
    rows were the thing that survived.

    A shrinking re-pass is not hypothetical — a tokenizer upgrade (the
    LatinCy migration was one), a tightening of ``is_valid_lemma``
    (every past edit to it rejected more), or an edited chunk that kept
    its ``chunk_id`` all produce it.

    Keyed on ``attempts``, not on ``rows``. A chunk that yielded nothing
    this pass contributes no insert at all, and it is precisely the
    chunk whose entire previous output is now stale — deleting by the
    rows about to be written would skip it. Issued per flush batch and
    in the same transaction as the insert, rather than once up front:
    an up-front delete would lose every lemma in the corpus if the run
    were interrupted.

    ``OR REPLACE`` stays on the insert even though the delete makes it
    redundant for the case it was added for (overwriting legacy rows
    that predate migration 0008's pos/feats columns). It is now only a
    backstop against the same chunk appearing twice in one batch, which
    nothing produces today.

    Each tuple carries ``lemma_fold`` (added in migration 0018) after
    ``lemma`` so the KWIC index can seek by case-folded value instead
    of a runtime ``LOWER(lemma)`` that disables the index. ``lang``
    (migration 0032) is the last column — NULL for an ordinary token,
    the alternate language for a cross-script run (#430).

    ``attempts`` carries the ``chunk_lemma_state`` markers for the same
    chunks and is written in the SAME transaction. A chunk recorded as
    attempted whose lemmas were rolled back by an interrupt would be
    skipped forever, which is the bug in the other direction.
    """

    if not rows and not attempts:
        return
    # No `if rows:` / `if attempts:` guards — `executemany` over an empty
    # sequence is already a no-op, and a wholly barren commit batch
    # (markers, no lemma rows) is the normal case for an OCR-damaged
    # corpus rather than an exception to branch on.
    conn.executemany(
        "DELETE FROM chunk_lemmas WHERE chunk_id = ?",
        [(chunk_id,) for chunk_id, _text_hash, _count in attempts],
    )
    conn.executemany(
        "INSERT OR REPLACE INTO chunk_lemmas "
        "(chunk_id, token_index, surface_form, surface_start, "
        " surface_end, lemma, lemma_fold, pos, feats, lang) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        rows,
    )
    conn.executemany(
        "INSERT INTO chunk_lemma_state (chunk_id, text_hash, token_count) "
        "VALUES (?, ?, ?) "
        "ON CONFLICT(chunk_id) DO UPDATE SET "
        "  text_hash = excluded.text_hash, "
        "  token_count = excluded.token_count, "
        "  lemmatized_at = CURRENT_TIMESTAMP",
        attempts,
    )
    conn.commit()
