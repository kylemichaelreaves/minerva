"""``minerva chat`` — interactive REPL against the corpus.

Largest of the top-level commands by line count — keeps the
follow-up-rewrite path, pin/unpin/reset commands, and history
threading all in one place so the REPL's behavior is auditable from
a single ``while True`` loop.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from dataclasses import dataclass, field

from .. import agent, embed, llm, retrieve
from ._shared import (
    add_common_db_arg,
    add_llm_args,
    add_reply_lang_arg,
    add_retrieval_args,
    make_backend,
    maybe_embedder,
)
from .terms._io import _with_db


@dataclass
class _Session:
    """What the REPL remembers between turns."""

    history: list[llm.Message] = field(default_factory=list)
    # Mirrors all user queries (including ones where backend is `none`
    # or the answer abstained — neither populates `history`, but those
    # turns still inform the retrieval context).
    recent_user: list[str] = field(default_factory=list)
    pinned: list[retrieve.Hit] = field(default_factory=list)
    last_hits: list[retrieve.Hit] = field(default_factory=list)


def _reset(session: _Session) -> None:
    session.history.clear()
    session.recent_user.clear()
    session.pinned.clear()
    session.last_hits = []
    print("(history and pins cleared)")


def _show_pins(session: _Session) -> None:
    if not session.pinned:
        print("(no pins)")
        return
    for i, h in enumerate(session.pinned, 1):
        print(f"  [P{i}] {retrieve.format_locator(h.meta)}")


def _pin(session: _Session, arg: str) -> None:
    last_hits, pinned = session.last_hits, session.pinned
    if not last_hits:
        print("(nothing to pin yet — ask a question first)")
        return
    try:
        idx = int(arg)
    except ValueError:
        print(f"(usage: /pin <index 1..{len(last_hits)}>)")
        return
    if not 1 <= idx <= len(last_hits):
        print(f"(index out of range; have {len(last_hits)} hits)")
        return
    hit = last_hits[idx - 1]
    if any(p.chunk_id == hit.chunk_id for p in pinned):
        print(f"(already pinned: {retrieve.format_locator(hit.meta)})")
    else:
        pinned.append(hit)
        print(f"(pinned [P{len(pinned)}] {retrieve.format_locator(hit.meta)})")


def _unpin(session: _Session, arg: str) -> None:
    pinned = session.pinned
    if arg in {"", "all"}:
        pinned.clear()
        print("(all pins cleared)")
        return
    try:
        idx = int(arg)
    except ValueError:
        print("(usage: /unpin <index> | /unpin all)")
        return
    if not 1 <= idx <= len(pinned):
        print(f"(index out of range; have {len(pinned)} pins)")
        return
    removed = pinned.pop(idx - 1)
    print(f"(unpinned {retrieve.format_locator(removed.meta)})")


def _run_command(session: _Session, q: str) -> bool:
    """Run ``q`` if it is a REPL command; False means it is a question."""

    ql = q.lower()
    command, _, arg = ql.partition(" ")
    arg = arg.strip()
    if ql in {"/reset", ":reset"}:
        _reset(session)
    elif ql == "/pinned":
        _show_pins(session)
    elif command == "/pin":
        _pin(session, arg)
    elif command == "/unpin":
        _unpin(session, arg)
    else:
        return False
    return True


def _retrieval_query(
    args: argparse.Namespace, backend: llm.LLMBackend, session: _Session, q: str
) -> str:
    if not (getattr(args, "rewrite", False) and session.history and backend.name != "none"):
        return agent.build_retrieval_query(q, session.recent_user)
    rewritten = agent.rewrite_query(backend, session.history, q)
    if rewritten:
        print(f"  (rewrote → {rewritten!r})", file=sys.stderr)
        return rewritten
    retrieval_query = agent.build_retrieval_query(q, session.recent_user)
    print(
        "  (rewrite failed; falling back to naive concatenation)",
        file=sys.stderr,
    )
    return retrieval_query


def _ask(
    args: argparse.Namespace,
    conn: sqlite3.Connection,
    embedder: embed.Embedder | None,
    backend: llm.LLMBackend,
    session: _Session,
    q: str,
) -> None:
    """Answer one question, print it, and thread it into the session."""

    retrieval_query = _retrieval_query(args, backend, session, q)
    reply_lang = None if args.reply_lang == "auto" else args.reply_lang
    try:
        ans = agent.answer(
            conn=conn,
            query=q,
            backend=backend,
            top_k=args.top_k,
            lang=None if args.lang == "any" else args.lang,
            corpus=None if args.corpus == "any" else args.corpus,
            speaker=args.speaker,
            embedder=embedder,
            history=session.history,
            retrieval_query=retrieval_query,
            pinned=session.pinned,
            reply_lang=reply_lang,
        )
    except llm.LLMError as exc:
        print(str(exc), file=sys.stderr)
        return
    print(agent.render_answer(ans))
    print()
    if not ans.abstained:
        session.last_hits = ans.hits
    if not ans.abstained and backend.name != "none":
        session.history.append(llm.Message(role="user", content=q))
        session.history.append(llm.Message(role="assistant", content=ans.response))
    session.recent_user.append(q)


@_with_db
def cmd_chat(args: argparse.Namespace, conn: sqlite3.Connection) -> int:
    embedder = maybe_embedder(args, conn)
    try:
        backend = make_backend(args)
    except llm.LLMError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(f"minerva chat ({backend.name} backend, lang={args.lang}, corpus={args.corpus}).")
    print(
        "  exit | /reset | /pin <i> | /unpin <i|all> | /pinned"
        + ("  [rewrite ON]" if getattr(args, "rewrite", False) else "")
    )
    session = _Session()
    while True:
        try:
            q = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0
        if not q:
            continue
        if q.lower() in {"exit", "quit", ":q"}:
            return 0
        if not _run_command(session, q):
            _ask(args, conn, embedder, backend, session, q)


def register(parent_subparsers: argparse._SubParsersAction) -> None:  # type: ignore[type-arg]
    pc = parent_subparsers.add_parser("chat", help="Interactive REPL.")
    add_common_db_arg(pc)
    add_retrieval_args(pc)
    add_reply_lang_arg(pc)
    add_llm_args(pc)
    pc.add_argument(
        "--rewrite",
        action="store_true",
        help=(
            "Use the LLM to rewrite each follow-up into a standalone "
            "retrieval query (extra LLM call per turn)."
        ),
    )
    pc.set_defaults(func=cmd_chat)
