"""`refs build` refuses a DB with nothing in scope to read (#1032).

A 14i-ter window ran from a worktree whose own ``data/index.sqlite`` was
empty. It printed "scanned 0 chunks" and exited 0, which reads like the
no-op a correct re-run prints.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from minerva import store
from minerva.cli import build_parser
from minerva.cli.refs.build import cmd_refs_build

STRATEGIES = ["rules", "embed-verify", "llm-verify"]


def _run(db: Path, *extra: str) -> int:
    return cmd_refs_build(build_parser().parse_args(["refs", "build", "--db", str(db), *extra]))


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_an_index_with_no_chunks_is_refused(tmp_path, capsys, strategy) -> None:
    db = tmp_path / "empty.sqlite"
    store.open_db(db).close()
    assert _run(db, "--strategy", strategy) == 2
    err = capsys.readouterr().err
    assert "no chunks" in err
    assert str(db) in err


@pytest.mark.parametrize("strategy", STRATEGIES)
def test_an_author_with_no_chunks_is_refused(
    populated_db: sqlite3.Connection, db_path, capsys, strategy
) -> None:
    assert _run(db_path, "--strategy", strategy, "--source-author", "Platon") == 2
    err = capsys.readouterr().err
    assert "'Platon'" in err
    assert str(db_path) in err


def test_a_missing_index_is_refused_and_not_created(tmp_path, capsys) -> None:
    db = tmp_path / "typo.sqlite"
    assert _run(db) == 2
    assert str(db) in capsys.readouterr().err
    assert not db.exists()


def test_an_author_whose_chunks_are_all_current_is_still_a_clean_no_op(
    populated_db: sqlite3.Connection, db_path, capsys
) -> None:
    """The skip cache makes a repeat run scan 0. That one is a real no-op."""
    assert _run(db_path, "--source-author", "Plato") == 0
    capsys.readouterr()
    assert _run(db_path, "--source-author", "Plato") == 0
    assert "scanned 0 chunks" in capsys.readouterr().out


def test_an_author_with_no_rule_module_scans_nothing_and_still_succeeds(
    populated_db: sqlite3.Connection, db_path, capsys, monkeypatch
) -> None:
    """Under ``--rescan-all`` too, so the scanned count cannot be the guard."""
    from minerva.refs import rules as refs_rules

    monkeypatch.setattr(refs_rules, "_rules_for_author", lambda author: ())
    assert _run(db_path, "--source-author", "Plato", "--rescan-all") == 0
    assert "scanned 0 chunks" in capsys.readouterr().out
