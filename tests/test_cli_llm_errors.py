"""``minerva ask`` / ``minerva chat`` when the backend fails mid-answer.

A reply cut off at the length limit raises instead of returning the partial
text (#1036), so the CLI has to report it rather than print a traceback.
"""

from __future__ import annotations

from conftest import StubBackend

from minerva import agent, llm
from minerva.cli import ask_cmd, build_parser, chat_cmd


def _patch(monkeypatch, module, backend, conn):
    # The fixture owns the connection, so it is closed for us.
    monkeypatch.setattr(module.store, "open_db", lambda _p: conn)
    monkeypatch.setattr(module, "make_backend", lambda _a: backend)
    monkeypatch.setattr(module, "maybe_embedder", lambda _a, _c: None)


def test_ask_reports_a_backend_error(monkeypatch, populated_db, db_path, capsys):
    _patch(
        monkeypatch,
        ask_cmd,
        StubBackend(reply=llm.LLMTruncatedError("reply cut off")),
        populated_db,
    )
    args = build_parser().parse_args(["ask", "--db", str(db_path), "What is justice?"])
    assert ask_cmd.cmd_ask(args) == 1
    assert "reply cut off" in capsys.readouterr().err


def test_chat_reports_a_backend_error_and_keeps_the_session(
    monkeypatch, populated_db, db_path, capsys
):
    _patch(monkeypatch, chat_cmd, StubBackend(), populated_db)
    replies = iter([llm.LLMTruncatedError("reply cut off"), None])
    real_answer = agent.answer
    histories: list[int] = []

    def answer(**kwargs):
        histories.append(len(kwargs["history"]))
        exc = next(replies)
        if exc is not None:
            raise exc
        return real_answer(**kwargs)

    monkeypatch.setattr(chat_cmd.agent, "answer", answer)
    typed = iter(["What is justice?", "What is justice?", "exit"])
    monkeypatch.setattr("builtins.input", lambda _p: next(typed))
    args = build_parser().parse_args(["chat", "--db", str(db_path)])
    assert chat_cmd.cmd_chat(args) == 0
    assert "reply cut off" in capsys.readouterr().err
    assert histories == [0, 0], "a failed turn must not enter the history"
