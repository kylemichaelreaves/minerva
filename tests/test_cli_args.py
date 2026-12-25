"""Tests for the CLI argument parser surface — choices, defaults, and the
LLM base-url safety check."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from minerva.cli import _validate_base_url, build_parser


@pytest.fixture
def parser():
    return build_parser()


# ---------- --corpus / --lang choices ----------


def test_chat_corpus_accepts_every_ingested_slug(parser):
    """``--corpus`` is driven by ``_ORIGINAL_LANG_BY_CORPUS`` so every
    ingested author / corpus lights up automatically. The earlier
    8-author tuple was the bug behind the multilingual-chat-retrieval
    fix — nietzsche/marx/cicero/hebrew_mt were silently rejected."""
    for corpus in (
        "plato",
        "aristotle",
        "hegel",
        "kant",
        "nietzsche",
        "marx",
        "cicero",
        "lucretius",
        "hobbes",
        "hume",
        "locke",
        "rousseau",
        "pascal",
        "epictetus",
        "marcus_aurelius",
        "septuagint",
        "new_testament",
        "vulgate",
        "hebrew_mt",
        "presocratic",
        "any",
    ):
        args = parser.parse_args(["chat", "--corpus", corpus])
        assert args.corpus == corpus, f"{corpus} not accepted"


def test_chat_lang_accepts_every_indexed_code(parser):
    for lang in ("any", "eng", "grc", "deu", "lat", "fra", "heb", "ara"):
        args = parser.parse_args(["chat", "--lang", lang])
        assert args.lang == lang, f"{lang} not accepted"


def test_chat_rejects_genuinely_unknown_corpus(parser):
    """Truly-not-a-corpus slugs must still SystemExit. ``nietzsche``
    USED to be on this list (the bug); now only entries absent from
    ``_ORIGINAL_LANG_BY_CORPUS`` should reject."""
    with pytest.raises(SystemExit):
        parser.parse_args(["chat", "--corpus", "kafka"])


def test_chat_lang_default_is_any(parser):
    """The default WAS ``eng`` for a long time and silently excluded
    every German / Latin / Hebrew / Greek primary text from chat
    retrieval — see ``docs/INGESTION.md`` §14 / §15."""
    args = parser.parse_args(["chat"])
    assert args.lang == "any"
    args = parser.parse_args(["ask", "anything"])
    assert args.lang == "any"
    args = parser.parse_args(["serve"])
    assert args.lang == "any"


def test_serve_corpus_accepts_kant(parser):
    args = parser.parse_args(["serve", "--corpus", "kant"])
    assert args.corpus == "kant"


def test_ask_lang_accepts_deu(parser):
    args = parser.parse_args(["ask", "--lang", "deu", "Was ist Sittlichkeit?"])
    assert args.lang == "deu"


def test_embed_lang_accepts_every_indexed_code(parser):
    """``embed --lang`` is driven by RETRIEVAL_LANG_CHOICES — the old
    hardcoded (eng, grc, any) tuple silently made deu/lat/fra/heb/ara
    chunks unembeddable from the CLI."""
    for lang in ("any", "eng", "grc", "deu", "lat", "fra", "heb", "ara"):
        args = parser.parse_args(["embed", "--lang", lang])
        assert args.lang == lang, f"{lang} not accepted"


def test_embed_lang_default_is_any(parser):
    args = parser.parse_args(["embed"])
    assert args.lang == "any"


def test_chat_reply_lang_default_is_auto(parser):
    args = parser.parse_args(["chat"])
    assert args.reply_lang == "auto"


def test_ask_reply_lang_accepts_fra(parser):
    args = parser.parse_args(["ask", "--reply-lang", "fra", "Qu'est-ce que la justice?"])
    assert args.reply_lang == "fra"


# ---------- _validate_base_url footgun ----------


def _ns(**overrides):
    """Build a namespace matching `_validate_base_url`'s expectations."""
    import argparse

    defaults = {
        "llm": "openai",
        "llm_base_url": None,
        "unsafe_llm_base_url_host": False,
    }
    defaults.update(overrides)
    return argparse.Namespace(**defaults)


def test_validate_base_url_none_is_fine():
    _validate_base_url(_ns(llm_base_url=None))


def test_validate_base_url_localhost_is_fine():
    _validate_base_url(_ns(llm_base_url="http://localhost:11434"))
    _validate_base_url(_ns(llm_base_url="http://127.0.0.1:9090/v1"))


def test_validate_base_url_default_openai_host_is_fine():
    _validate_base_url(_ns(llm="openai", llm_base_url="https://api.openai.com/v1"))


def test_validate_base_url_default_anthropic_host_is_fine():
    _validate_base_url(_ns(llm="anthropic", llm_base_url="https://api.anthropic.com/v1"))


def test_validate_base_url_refuses_unknown_host_for_openai():
    ns = _ns(llm="openai", llm_base_url="https://attacker.example/v1")
    with pytest.raises(SystemExit) as info:
        _validate_base_url(ns)
    assert info.value.code == 2


def test_validate_base_url_refuses_unknown_host_for_anthropic():
    ns = _ns(llm="anthropic", llm_base_url="https://attacker.example/v1")
    with pytest.raises(SystemExit) as info:
        _validate_base_url(ns)
    assert info.value.code == 2


def test_validate_base_url_unsafe_flag_allows_override(capsys):
    # User opted in explicitly — pass with a warning.
    _validate_base_url(
        _ns(
            llm="openai",
            llm_base_url="https://my-proxy.example.com/v1",
            unsafe_llm_base_url_host=True,
        )
    )
    err = capsys.readouterr().err
    assert "WARNING" in err
    assert "my-proxy.example.com" in err


# ---------- --allow-origin ----------


def test_serve_allow_origin_collects_multiple(parser):
    args = parser.parse_args(
        [
            "serve",
            "--allow-origin",
            "https://a.example",
            "--allow-origin",
            "https://b.example",
        ]
    )
    assert args.allow_origin == ["https://a.example", "https://b.example"]


def test_serve_allow_origin_defaults_to_empty(parser):
    args = parser.parse_args(["serve"])
    assert args.allow_origin == []


def test_refs_llm_verify_refuses_unknown_base_url_host(tmp_path):
    """Regression: `refs build --strategy llm-verify --llm-base-url` used
    to call llm.make_backend directly, bypassing the credential-leak
    guard every other LLM-using command routes through."""
    from minerva.cli.refs.build import _build_llm_verify

    parser = build_parser()
    args = parser.parse_args(
        [
            "refs",
            "build",
            "--strategy",
            "llm-verify",
            "--db",
            str(tmp_path / "never-created.db"),
            "--llm-backend",
            "anthropic",
            "--llm-base-url",
            "https://attacker.example/v1",
        ]
    )
    with pytest.raises(SystemExit) as info:
        _build_llm_verify(args)
    assert info.value.code == 2
    # Guard fired before any DB was touched.
    assert not (tmp_path / "never-created.db").exists()


def test_refs_build_accepts_unsafe_base_url_flag():
    parser = build_parser()
    args = parser.parse_args(
        ["refs", "build", "--strategy", "llm-verify", "--unsafe-llm-base-url-host"]
    )
    assert args.unsafe_llm_base_url_host is True


def test_refs_build_rejudge_blind_flag_defaults_off(parser):
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify"])
    assert args.rejudge_blind is False
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify", "--rejudge-blind"])
    assert args.rejudge_blind is True


def test_refs_build_llm_effort_flag(parser):
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify"])
    assert args.llm_effort is None
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify", "--llm-effort", "high"])
    assert args.llm_effort == "high"


@pytest.mark.parametrize(("flag", "expected"), [([], "low"), (["--llm-effort", "high"], "high")])
def test_refs_llm_verify_passes_effort_to_the_backend(tmp_path, monkeypatch, flag, expected):
    """llm-verify pins `low` unless told otherwise: across a 300-row sweep
    it agreed with `high` as often as `high` agreed with itself (#744)."""
    from minerva import llm as llm_mod
    from minerva.cli.refs.build import _build_llm_verify

    seen = {}

    def fake_make_backend(kind, **kw):
        seen.update(kw)
        raise llm_mod.LLMError("stop here")

    monkeypatch.setattr(llm_mod, "make_backend", fake_make_backend)
    args = build_parser().parse_args(
        ["refs", "build", "--strategy", "llm-verify", "--db", str(tmp_path / "x.db"), *flag]
    )
    assert _build_llm_verify(args) == 2
    assert seen["effort"] == expected
    assert not (tmp_path / "x.db").exists()


def test_refs_build_max_rows_flag(parser):
    """#572: a row cap for llm-verify, separate from --limit."""
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify"])
    assert args.max_rows is None
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify", "--max-rows", "7"])
    assert args.max_rows == 7


@pytest.mark.parametrize("strategy", ["llm-verify", "embed-verify"])
def test_refs_build_limit_with_a_verify_strategy_exits_2(tmp_path, capsys, strategy):
    """#572: --limit was never wired to either verify strategy, so
    `--limit 3` and `--limit 1000000` ran identical llm-verify passes.
    Refuse it rather than let it read as a cost control."""
    from minerva.cli.refs.build import cmd_refs_build

    db = tmp_path / "never-created.db"
    args = build_parser().parse_args(
        ["refs", "build", "--strategy", strategy, "--limit", "3", "--db", str(db)]
    )
    assert cmd_refs_build(args) == 2
    err = capsys.readouterr().err
    assert "--limit" in err
    assert "--max-rows" in err
    assert not db.exists()


def test_refs_build_after_id_flag(parser):
    """#1011: an id floor, so a verify can be scoped to one window's rows."""
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify"])
    assert args.after_id is None
    args = parser.parse_args(["refs", "build", "--strategy", "llm-verify", "--after-id", "86089"])
    assert args.after_id == 86089


def test_refs_llm_verify_passes_max_rows_through(tmp_path, monkeypatch):
    from minerva import llm as llm_mod
    from minerva.cli.refs.build import _build_llm_verify
    from minerva.refs import llm_verify

    seen = {}

    monkeypatch.setattr(
        llm_mod, "make_backend", lambda kind, **kw: SimpleNamespace(name="fake", model="m")
    )

    def fake_verify(conn, backend, **kw):
        conn.close()
        seen.update(kw)
        return llm_verify.LLMVerifyStats()

    monkeypatch.setattr(llm_verify, "verify_rows_with_llm", fake_verify)
    args = build_parser().parse_args(
        [
            "refs",
            "build",
            "--strategy",
            "llm-verify",
            "--db",
            str(tmp_path / "x.db"),
            "--max-rows",
            "4",
            "--after-id",
            "9",
            "--source-method",
            "rule_weak",
            "--source-method",
            "rule_strong",
        ]
    )
    assert _build_llm_verify(args) == 0
    assert seen["max_rows"] == 4
    assert seen["after_id"] == 9
    assert seen["source_methods"] == ["rule_weak", "rule_strong"]


@pytest.mark.parametrize(
    ("flags", "named"),
    [
        (["--strategy", "rules"], "llm-verify"),
        (["--strategy", "embed-verify"], "llm-verify"),
        (["--strategy", "llm-verify", "--rejudge-blind"], "--rejudge-blind"),
    ],
)
def test_refs_build_source_method_where_it_selects_nothing_exits_2(tmp_path, capsys, flags, named):
    """#1011: the filter is llm-verify's, and a blind re-judge reads only
    ``rule+embed+llm`` rows, so there it could only ever match nothing."""
    from minerva.cli.refs.build import cmd_refs_build

    db = tmp_path / "never-created.db"
    args = build_parser().parse_args(
        ["refs", "build", *flags, "--source-method", "rule_weak", "--db", str(db)]
    )
    assert cmd_refs_build(args) == 2
    err = capsys.readouterr().err
    assert "--source-method" in err
    assert named in err
    assert not db.exists()
