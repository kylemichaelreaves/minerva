"""``minerva serve`` — run the HTTP API + serve the SolidJS frontend.

Extracted from the original monolithic ``cli/__init__.py`` per the
maintainability audit; the dispatch wiring still happens in
``cli/__init__.py``'s ``build_parser``, which calls
:func:`register` to attach this subcommand.
"""

from __future__ import annotations

import argparse
import signal
import sqlite3
import sys
from pathlib import Path

from .. import concept_cache, conversations, llm, metrics, serve_lock, store, translations
from ..paths import REPO_ROOT, display_path
from ._shared import (
    DEFAULT_CONCEPT_CACHE_DB,
    DEFAULT_CONVERSATIONS_DB,
    DEFAULT_METRICS_DB,
    DEFAULT_TRANSLATIONS_DB,
    add_common_db_arg,
    add_llm_args,
    add_retrieval_args,
    auto_embedder,
    make_backend,
)


def _open_metrics_db(path: Path) -> sqlite3.Connection | None:
    """Open the timing history, or warn and serve without it.

    Unguarded, a truncated or non-SQLite `data/metrics.sqlite` raises
    `sqlite3.DatabaseError: file is not a database` here and the server
    dies before it serves anything — the operator loses a working reader
    because a metrics file went bad. Same principle as the Recorder
    dropping a sample it cannot write: the handlers already render empty
    payloads for a `None` connection.
    """

    try:
        return metrics.open_db(path, check_same_thread=False)
    except sqlite3.Error as exc:
        print(
            f"warning: could not open metrics db {path} ({exc}); "
            f"serving without timing history (pass --no-metrics to silence this)",
            file=sys.stderr,
        )
        return None


def _exit_on_sigterm(_signum: int, _frame: object) -> None:
    """Turn SIGTERM into `SystemExit` so the stack unwinds (#722).

    The default action ends the process on the spot, so the `finally` that
    closes the databases never ran. Ctrl-C was never affected: SIGINT already
    raises.
    """

    sys.exit(0)


def _refuse(running: str, db: Path) -> int:
    print(
        f"minerva serve refused: another server is already running ({running}) against {db}.",
        file=sys.stderr,
    )
    return 2


def cmd_serve(args: argparse.Namespace) -> int:
    from ..http import serve as http_serve

    running = serve_lock.find_running_server(args.db)
    if running:
        return _refuse(running, args.db)

    # BEFORE any database is opened. `make_backend` needs nothing but `args`,
    # and building it first removes the window rather than managing it: this
    # used to sit below four `open_db` calls, so the LLMError path returned
    # past four live connections without closing them (#614). Closing them in
    # a `finally` would also work and is a larger change; not opening them is
    # smaller and cannot be got wrong later.
    try:
        backend = make_backend(args)
    except llm.LLMError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    # Before the databases too: opening the index can run migrations, which two
    # servers starting at once must not both do.
    try:
        lock = serve_lock.write_serve_lock(args.db, host=args.host, port=args.port)
    except BlockingIOError:
        running = serve_lock.find_running_server(args.db)
        return _refuse(running or "it just stopped; try again", args.db)

    conn = store.open_db(args.db, check_same_thread=False)
    conversations_conn = conversations.open_db(args.conversations_db, check_same_thread=False)
    translations_conn = translations.open_db(args.translations_db, check_same_thread=False)
    # Persistent concept-expansion cache. Skipped when --no-concept-expand
    # was passed (no point opening a cache for a feature that's off).
    concept_cache_conn = (
        None
        if args.no_concept_expand
        else concept_cache.open_db(args.concept_cache_db, check_same_thread=False)
    )
    # Auto-load the embedder when embeddings exist in the index —
    # the long-running server should always do hybrid retrieval if it
    # can, even without --use-vectors on the command line. The CLI
    # `ask` command still uses maybe_embedder (explicit opt-in).
    embedder = auto_embedder(args, conn)
    # `--no-metrics` keeps the in-memory recent-request ring (Recorder
    # still runs at each dispatch site) but skips durable persistence.
    metrics_conn = None if args.no_metrics else _open_metrics_db(args.metrics_db)
    previous_sigterm = signal.signal(signal.SIGTERM, _exit_on_sigterm)
    try:
        http_serve.serve(
            host=args.host,
            port=args.port,
            static_dir=args.static,
            conn=conn,
            conversations_conn=conversations_conn,
            translations_conn=translations_conn,
            concept_cache_conn=concept_cache_conn,
            metrics_conn=metrics_conn,
            backend=backend,
            embedder=embedder,
            lang=None if args.lang == "any" else args.lang,
            corpus=None if args.corpus == "any" else args.corpus,
            speaker=args.speaker,
            top_k=args.top_k,
            allow_client_rewrite=not args.no_client_rewrite,
            force_rewrite=not args.no_auto_rewrite,
            enable_concept_expand=not args.no_concept_expand,
            allowed_origins=frozenset(args.allow_origin),
        )
    finally:
        signal.signal(signal.SIGTERM, previous_sigterm)
        serve_lock.clear_serve_lock(lock)
        # `serve` borrows these; nothing else closes them (#663).
        for c in (conn, conversations_conn, translations_conn, concept_cache_conn, metrics_conn):
            if c is not None:
                c.close()
    return 0


def register(parent_subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    psv = parent_subparsers.add_parser(
        "serve", help="Run the HTTP API and serve the SolidJS frontend."
    )
    add_common_db_arg(psv)
    add_retrieval_args(psv)
    add_llm_args(psv)
    psv.add_argument("--host", default="127.0.0.1", help="Bind address (default: 127.0.0.1).")
    psv.add_argument("--port", type=int, default=8000, help="Port to listen on (default: 8000).")
    psv.add_argument(
        "--no-client-rewrite",
        action="store_true",
        help=(
            "Reject `rewrite: true` from clients. Stops untrusted callers "
            "from doubling LLM token spend per turn; recommended whenever "
            "the listener is not on 127.0.0.1."
        ),
    )
    psv.add_argument(
        "--no-auto-rewrite",
        action="store_true",
        help=(
            "Disable server-side automatic follow-up rewriting. By default "
            "every multi-turn chat request runs an extra LLM call to "
            "expand the latest message into a standalone retrieval query, "
            "which substantially improves recall on follow-ups like 'what "
            "about for Hegel?'. Pass this flag to skip that call when "
            "latency or token cost matter more than retrieval quality."
        ),
    )
    psv.add_argument(
        "--no-concept-expand",
        action="store_true",
        help=(
            "Disable LLM concept expansion. By default the server runs "
            "an extra LLM call when a query's resolved corpus has a "
            "non-English original language, asking the model to surface "
            "2-4 key target-language terms (e.g., English 'failures' for "
            "a Nietzsche query → German 'Mißratenen'). The terms are "
            "appended to the retrieval query so the multilingual "
            "embedding model can find passages it would otherwise miss. "
            "Pass this flag to skip the call when latency or token "
            "cost matter more than cross-lingual retrieval quality."
        ),
    )
    psv.add_argument(
        "--allow-origin",
        action="append",
        default=[],
        metavar="ORIGIN",
        help=(
            "Origin to allow via CORS (repeatable). Loopback binds always "
            "include the API port and common Vite dev origins (:5173, "
            ":4173); pass extra origins here when needed."
        ),
    )
    psv.add_argument(
        "--static",
        type=Path,
        default=REPO_ROOT / "web" / "dist",
        help="Directory of built SolidJS assets (run `npm run build` in web/).",
    )
    psv.add_argument(
        "--conversations-db",
        type=Path,
        default=DEFAULT_CONVERSATIONS_DB,
        help=(
            "SQLite path for chat history. Kept separate from the corpus "
            f"index so re-ingests don't wipe conversations (default: "
            f"{display_path(DEFAULT_CONVERSATIONS_DB)})."
        ),
    )
    psv.add_argument(
        "--translations-db",
        type=Path,
        default=DEFAULT_TRANSLATIONS_DB,
        help=(
            "SQLite path for the reader's translation cache. Cache key is "
            "(source_text, target_lang); repeat selections skip the LLM. "
            f"Default: {display_path(DEFAULT_TRANSLATIONS_DB)}."
        ),
    )
    psv.add_argument(
        "--concept-cache-db",
        type=Path,
        default=DEFAULT_CONCEPT_CACHE_DB,
        help=(
            "SQLite path for the concept-expansion cache. Cache key is "
            "(normalized_query, corpus, target_lang); repeat questions skip "
            "the LLM concept-expansion call. Survives corpus re-ingests. "
            f"Default: {display_path(DEFAULT_CONCEPT_CACHE_DB)}."
        ),
    )
    psv.add_argument(
        "--metrics-db",
        type=Path,
        default=DEFAULT_METRICS_DB,
        help=(
            "SQLite path for request-timing history. Kept separate from the "
            "corpus index because `index --reset` unlinks that file, which "
            "would erase the history on exactly the event it records "
            f"(default: {display_path(DEFAULT_METRICS_DB)})."
        ),
    )
    psv.add_argument(
        "--no-metrics",
        action="store_true",
        help="Don't persist request timings. The in-memory recent-request ring stays on.",
    )
    psv.set_defaults(func=cmd_serve)
