"""The ``minerva chat`` REPL: pins, rewriting and leaving the session.

A backend failure mid-session is covered in ``test_cli_llm_errors.py``.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest
from conftest import StubBackend

from minerva import agent, llm
from minerva.cli import build_parser, chat_cmd

Session = Callable[..., tuple[int, str, str]]


@pytest.fixture
def chat(monkeypatch, populated_db, db_path, capsys) -> Session:
    """Type ``lines`` into a session; returns (exit code, stdout, stderr)."""

    def run(*lines: str, backend: llm.LLMBackend | None = None, flags: tuple[str, ...] = ()):
        typed = iter(lines)

        def read(_prompt: str) -> str:
            try:
                return next(typed)
            except StopIteration:
                raise EOFError from None

        monkeypatch.setattr(chat_cmd, "make_backend", lambda _a: backend or StubBackend())
        monkeypatch.setattr("builtins.input", read)
        args = build_parser().parse_args(["chat", "--db", str(db_path), *flags])
        rc = chat_cmd.cmd_chat(args)
        out, err = capsys.readouterr()
        return rc, out, err

    return run


@pytest.mark.parametrize("word", ["exit", "QUIT", ":q"])
def test_an_exit_word_ends_the_session(chat, word) -> None:
    rc, out, _ = chat("", word, "/pinned")
    assert rc == 0
    assert "(no pins)" not in out, "nothing after the exit word may run"


def test_end_of_input_ends_the_session(chat) -> None:
    rc, out, _ = chat("/pinned")
    assert rc == 0
    assert out.endswith("(no pins)\n\n")


def test_a_backend_that_cannot_start_exits_two(monkeypatch, populated_db, db_path, capsys) -> None:
    def refuse(_args):
        raise llm.LLMError("no API key")

    monkeypatch.setattr(chat_cmd, "make_backend", refuse)
    assert chat_cmd.cmd_chat(build_parser().parse_args(["chat", "--db", str(db_path)])) == 2
    assert "no API key" in capsys.readouterr().err


def test_pinning_before_any_answer_is_refused(chat) -> None:
    _, out, _ = chat("/pin 1")
    assert "(nothing to pin yet" in out


def test_pins_are_added_once_listed_and_removed(chat) -> None:
    _, out, _ = chat(
        "divided line",
        "/pin 1",
        "/pin 1",
        "/pinned",
        "/unpin 1",
        "/pinned",
    )
    assert "(pinned [P1] Plato" in out
    assert "(already pinned: Plato" in out
    assert "  [P1] Plato" in out
    assert "(unpinned Plato" in out
    assert out.rstrip().endswith("(no pins)")


def test_bad_pin_arguments_explain_themselves(chat) -> None:
    _, out, _ = chat("divided line", "/pin x", "/pin 99", "/unpin x", "/unpin 4")
    assert "(usage: /pin <index 1.." in out
    assert "(index out of range; have " in out
    assert "(usage: /unpin <index> | /unpin all)" in out
    assert "(index out of range; have 0 pins)" in out


@pytest.mark.parametrize("command", ["/unpin", "/unpin all", "/unpin ALL", "/UNPIN"])
def test_unpin_without_an_index_clears_every_pin(chat, command) -> None:
    _, out, _ = chat("divided line", "/pin 1", command, "/pinned")
    assert "(all pins cleared)" in out
    assert out.rstrip().endswith("(no pins)")


def test_reset_forgets_pins_hits_and_history(chat, monkeypatch) -> None:
    histories: list[int] = []
    real_answer = agent.answer

    def answer(**kwargs):
        histories.append(len(kwargs["history"]))
        return real_answer(**kwargs)

    monkeypatch.setattr(chat_cmd.agent, "answer", answer)
    question = "divided line"
    _, out, _ = chat(question, question, "/pin 1", "/reset", "/pinned", "/pin 1", question)
    assert histories == [0, 2, 0]
    assert "(history and pins cleared)\n(no pins)\n(nothing to pin yet" in out


def _retrieval_queries(monkeypatch) -> list[str]:
    seen: list[str] = []
    real_answer = agent.answer

    def answer(**kwargs):
        seen.append(kwargs["retrieval_query"])
        return real_answer(**kwargs)

    monkeypatch.setattr(chat_cmd.agent, "answer", answer)
    return seen


def test_rewrite_replaces_the_retrieval_query_of_a_follow_up(chat, monkeypatch) -> None:
    seen = _retrieval_queries(monkeypatch)
    monkeypatch.setattr(chat_cmd.agent, "rewrite_query", lambda *_a: "Plato cave shadows")
    _, out, err = chat("divided line", "and the wall?", flags=("--rewrite",))
    assert "[rewrite ON]" in out
    assert seen == ["divided line", "Plato cave shadows"]
    assert err.count("(rewrote → 'Plato cave shadows')") == 1


def test_a_failed_rewrite_falls_back_to_the_earlier_questions(chat, monkeypatch) -> None:
    seen = _retrieval_queries(monkeypatch)
    monkeypatch.setattr(chat_cmd.agent, "rewrite_query", lambda *_a: None)
    _, _, err = chat("divided line", "and the wall?", flags=("--rewrite",))
    assert "(rewrite failed; falling back to naive concatenation)" in err
    assert seen[1] == agent.build_retrieval_query("and the wall?", ["divided line"])


def test_a_bare_pin_shows_the_usage(chat, monkeypatch) -> None:
    asked = _retrieval_queries(monkeypatch)
    _, out, _ = chat("/pin", "divided line", "/pin")
    assert "(nothing to pin yet" in out
    assert "(usage: /pin <index 1.." in out
    assert asked == ["divided line"]


def test_a_word_that_only_starts_like_a_command_is_not_that_command(chat, monkeypatch) -> None:
    asked = _retrieval_queries(monkeypatch)
    _, out, _ = chat("divided line", "/pin 1", "/unpinall", "/pinned")
    assert "(all pins cleared)" not in out
    assert "  [P1] Plato" in out
    assert len(asked) == 2
