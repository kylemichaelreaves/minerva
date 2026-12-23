"""#548 — `terms lemmatize --corpora`, and the aggregate it leaves behind."""

from __future__ import annotations

import argparse

import pytest
from conftest import make_chunk
from test_lemmatize_apparatus import _query, _run, _seed, _set_block_type

from minerva.cli.terms import register_subparsers
from minerva.concordance import aggregate


def _three_corpora(tmp_path):
    return _seed(
        tmp_path,
        [
            make_chunk(chunk_id="plato", ord=0, text="virtue"),
            make_chunk(
                chunk_id="kjv",
                ord=1,
                corpus="kjv",
                author="King James Bible",
                work="Job",
                text="wind",
            ),
            make_chunk(
                chunk_id="hume", ord=2, corpus="hume", author="Hume", work="Treatise", text="habit"
            ),
        ],
    )


def _lemmatized(db):
    return {r[0] for r in _query(db, "SELECT chunk_id FROM chunk_lemma_state")}


def test_corpora_restricts_the_pass(tmp_path):
    db = _three_corpora(tmp_path)
    assert _run(db, corpora="plato, hume") == 0
    assert _lemmatized(db) == {"plato", "hume"}


def test_a_slug_that_is_not_its_authors_name_still_matches(tmp_path):
    db = _three_corpora(tmp_path)
    assert _run(db, corpora="kjv") == 0
    assert _lemmatized(db) == {"kjv"}


def test_an_unknown_slug_is_an_error(tmp_path, capsys):
    db = _three_corpora(tmp_path)
    assert _run(db, corpora="plato,platon") == 2
    assert "unknown corpus platon" in capsys.readouterr().err
    assert _lemmatized(db) == set()


def test_the_apparatus_purge_stays_inside_the_scope(tmp_path):
    db = _three_corpora(tmp_path)
    assert _run(db) == 0
    _set_block_type(db, "plato", "note")
    _set_block_type(db, "hume", "note")
    assert _run(db, corpora="plato") == 0
    assert _lemmatized(db) == {"kjv", "hume"}


def test_a_pass_with_nothing_to_do_still_catches_the_leaderboard_up(tmp_path):
    """An interrupted pass commits its lemmas but never aggregates, and the
    next one finds every chunk already done."""
    db = _three_corpora(tmp_path)
    assert _run(db, skip_aggregate=True) == 0
    assert _query(db, "SELECT COUNT(*) FROM lemma_counts") == [(0,)]
    assert _run(db, skip_aggregate=False, dry_run=True) == 0
    assert _query(db, "SELECT COUNT(*) FROM lemma_counts") == [(0,)]
    assert _run(db, skip_aggregate=False) == 0
    assert _query(db, "SELECT COUNT(*) FROM lemma_counts WHERE scope_kind = 'work'") == [(3,)]


@pytest.mark.parametrize(("flags", "full_builds"), [([], 1), (["--changed-only"], 0)])
def test_aggregate_lemmas_changed_only(tmp_path, monkeypatch, flags, full_builds):
    db = _three_corpora(tmp_path)
    assert _run(db, skip_aggregate=False) == 0
    calls = []
    real = aggregate.build
    monkeypatch.setattr(aggregate, "build", lambda *a, **k: calls.append(1) or real(*a, **k))
    parser = argparse.ArgumentParser()
    register_subparsers(parser.add_subparsers())
    args = parser.parse_args(["terms", "aggregate-lemmas", "--db", str(db), *flags])
    assert args.func(args) == 0
    assert len(calls) == full_builds
