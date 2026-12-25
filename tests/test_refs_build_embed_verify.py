"""``refs build --strategy embed-verify`` — which passes run, and on what.

The two passes themselves are covered in ``test_refs_embed_verify.py``.
"""

from __future__ import annotations

import sqlite3

import numpy as np
import pytest

from minerva import cli, embed, store
from minerva.cli.refs import build as build_mod
from minerva.refs import schema as refs_schema


class _Embedder:
    def encode(self, phrases, **_: object) -> np.ndarray:
        return np.tile(np.array([1, 0], dtype=np.float32), (len(list(phrases)), 1))


@pytest.fixture
def embedded_db(populated_db: sqlite3.Connection, monkeypatch) -> sqlite3.Connection:
    """Every chunk on one vector, and one quoted row for PASS A."""

    populated_db.execute(
        "INSERT INTO embeddings(chunk_id, model, dim, vector) SELECT chunk_id, 'fake', 2, ? "
        "FROM chunks",
        (np.array([1, 0], dtype=np.float32).tobytes(),),
    )
    target = refs_schema.ensure_target(
        populated_db, canonical_author="Aristotle", canonical_work="Nicomachean Ethics"
    )
    refs_schema.insert_cross_reference(
        populated_db,
        source_chunk_id="rep-509d",
        target_id=target.id,
        target_chunk_id="ne-1097b",
        reference_type="quotes",
        source_form_snapshot="Aristotle",
        quoted_phrase="the good of any thing",
        confidence=0.55,
        source_method="rule_weak",
        curator_status="auto",
    )
    populated_db.commit()
    monkeypatch.setattr(embed, "Embedder", _Embedder)
    return populated_db


@pytest.fixture
def build(db_path, capsys, monkeypatch):
    # The command never closes its connection, which the ResourceWarning
    # gate reports. Opened from here, the connection is closed for us.
    monkeypatch.setattr(build_mod, "_open", lambda args: store.open_db(args.db))

    def run(*extra: str) -> tuple[int, str, str]:
        command = ["refs", "build", "--db", str(db_path), "--strategy", "embed-verify"]
        rc = cli.main([*command, "--min-chunk-chars", "0", *extra])
        out, err = capsys.readouterr()
        return rc, out, err

    return run


def test_both_passes_run_and_report(embedded_db, build) -> None:
    rc, out, _ = build("--pair", "Plato/Aristotle")
    assert rc == 0
    assert "examined=1  promoted=1  rejected=0" in out
    assert "allusion sweep across 1 channel(s)" in out
    methods = embedded_db.execute(
        "SELECT source_method, COUNT(*) FROM cross_references GROUP BY 1 ORDER BY 1"
    ).fetchall()
    assert [tuple(m) for m in methods][-1] == ("rule+embed", 1)
    assert "embed_only" in [m[0] for m in methods]


def test_a_pass_can_be_skipped(embedded_db, build) -> None:
    rc, out, _ = build("--skip-allusions")
    assert rc == 0
    assert "PASS A" in out
    assert "PASS B" not in out
    rc, out, _ = build("--skip-verify", "--pair", "Plato Aristotle", "--pair", "Hegel/Plato")
    assert rc == 0
    assert "PASS A" not in out
    assert "across 2 channel(s)" in out


def test_a_malformed_pair_exits_two(embedded_db, build) -> None:
    rc, _, err = build("--skip-verify", "--pair", "Plato")
    assert rc == 2
    assert "use 'Source/Target' or 'Source Target' shape" in err


def test_author_filters_narrow_the_default_pairs(embedded_db, build) -> None:
    rc, out, _ = build("--skip-verify", "--source-author", "Hegel", "--target-author", "Plato")
    assert rc == 0
    assert "across 1 channel(s)" in out


def test_filters_that_leave_no_pair_are_not_an_error(embedded_db, build) -> None:
    rc, _, err = build("--skip-verify", "--target-author", "Nobody")
    assert rc == 0
    assert "no allusion pairs to sweep after filters" in err


def test_an_index_without_embeddings_is_refused(populated_db, build) -> None:
    rc, _, err = build()
    assert rc == 2
    assert "no embeddings present" in err


def test_a_missing_embeddings_backend_exits_two(embedded_db, build, monkeypatch) -> None:
    def unavailable():
        raise embed.EmbeddingsUnavailable("not installed")

    monkeypatch.setattr(embed, "Embedder", unavailable)
    rc, _, err = build()
    assert rc == 2
    assert "not installed" in err
