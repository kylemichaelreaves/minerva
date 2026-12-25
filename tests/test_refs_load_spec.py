"""``minerva refs load-spec`` — dry-run accuracy and write semantics.

Pins the 2026-06-10 audit fix: dry-run used to return the dedup-skip
sentinel for every would-insert (the summary always said inserted=0)
and ``ensure_target`` wrote reference_targets rows that survived only
because the connection happened to close without a commit. Dry-run now
counts would-inserts and rolls back explicitly.
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path

import pytest

pytest.importorskip("yaml")

from minerva.cli.refs.load_spec_cmd import cmd_refs_load_spec

SPEC = """\
version: 1
references:
  - source:
      chunk_id: "rep-509d"
    target:
      author: Aristotle
      work: "De anima"
    type: cites
    source_form: "as Aristotle says"
  - source:
      chunk_id: "rep-514a"
    target:
      author: Aristotle
      work: "De anima"
    type: alludes
"""


def _args(db_path: Path, spec_path: Path, *, dry_run: bool) -> argparse.Namespace:
    return argparse.Namespace(db=db_path, paths=[str(spec_path)], dry_run=dry_run)


def _counts(db_path: Path) -> tuple[int, int]:
    conn = sqlite3.connect(db_path)
    try:
        targets = conn.execute(
            "SELECT COUNT(*) FROM reference_targets "
            "WHERE canonical_author = 'Aristotle' AND canonical_work = 'De anima'"
        ).fetchone()[0]
        xrefs = conn.execute("SELECT COUNT(*) FROM cross_references").fetchone()[0]
        return targets, xrefs
    finally:
        conn.close()


def test_dry_run_reports_would_inserts_and_writes_nothing(
    populated_db, db_path: Path, tmp_path: Path, capsys
):
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(SPEC, encoding="utf-8")

    rc = cmd_refs_load_spec(_args(db_path, spec_path, dry_run=True))
    assert rc == 0

    captured = capsys.readouterr()
    # Both references would be inserted — the old code reported
    # inserted=0 because dry-run returned the dedup-skip sentinel.
    assert "inserted=2" in captured.err
    assert "skipped=0" in captured.err
    assert "dry-run" in captured.err
    assert captured.out.count("would insert") == 2

    # Nothing persisted: not the cross_references rows AND not the
    # reference_targets row ensure_target created while resolving.
    assert _counts(db_path) == (0, 0)


def test_real_run_inserts_and_rerun_dedups(populated_db, db_path: Path, tmp_path: Path, capsys):
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(SPEC, encoding="utf-8")

    rc = cmd_refs_load_spec(_args(db_path, spec_path, dry_run=False))
    assert rc == 0
    assert "inserted=2" in capsys.readouterr().err
    assert _counts(db_path) == (1, 2)

    # Idempotent reload: everything dedups.
    rc = cmd_refs_load_spec(_args(db_path, spec_path, dry_run=False))
    assert rc == 0
    assert "skipped=2" in capsys.readouterr().err
    assert _counts(db_path) == (1, 2)


def test_dry_run_after_real_run_reports_skips(populated_db, db_path: Path, tmp_path: Path, capsys):
    """Dry-run must still distinguish would-insert from dedup-skip:
    against a DB that already has the rows, it reports skips."""

    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(SPEC, encoding="utf-8")

    cmd_refs_load_spec(_args(db_path, spec_path, dry_run=False))
    capsys.readouterr()

    rc = cmd_refs_load_spec(_args(db_path, spec_path, dry_run=True))
    assert rc == 0
    captured = capsys.readouterr()
    assert "inserted=0" in captured.err
    assert "skipped=2" in captured.err
    assert _counts(db_path) == (1, 2)


def test_directories_are_expanded_and_a_bad_file_does_not_stop_the_rest(
    populated_db, db_path: Path, tmp_path: Path, capsys
):
    specs = tmp_path / "specs"
    specs.mkdir()
    (specs / "a.yaml").write_text("version: 2\nreferences: []\n", encoding="utf-8")
    (specs / "b.yml").write_text(SPEC, encoding="utf-8")

    assert cmd_refs_load_spec(_args(db_path, specs, dry_run=False)) == 1

    err = capsys.readouterr().err
    assert "parse error in" in err
    assert "a.yaml" in err
    assert "inserted=2" in err
    assert _counts(db_path) == (1, 2)


def test_paths_that_name_no_spec_file_exit_two(populated_db, db_path: Path, tmp_path: Path, capsys):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert cmd_refs_load_spec(_args(db_path, empty, dry_run=False)) == 2
    assert "no YAML files found" in capsys.readouterr().err
    assert cmd_refs_load_spec(_args(db_path, tmp_path / "gone", dry_run=False)) == 2
    assert "path does not exist" in capsys.readouterr().err


def test_malformed_yaml_is_counted_and_the_next_file_still_loads(
    populated_db, db_path: Path, tmp_path: Path, capsys
):
    (tmp_path / "a.yaml").write_text("version: 1\nreferences: [\n", encoding="utf-8")
    (tmp_path / "b.yaml").write_text(SPEC, encoding="utf-8")
    assert cmd_refs_load_spec(_args(db_path, tmp_path, dry_run=False)) == 1
    err = capsys.readouterr().err
    assert "parse error in" in err
    assert "invalid YAML" in err
    assert "inserted=2, skipped=0, errors=1" in err


def test_an_unknown_target_chunk_is_one_error_not_a_crash(
    populated_db, db_path: Path, tmp_path: Path, capsys
):
    spec_path = tmp_path / "spec.yaml"
    spec_path.write_text(
        SPEC.replace('work: "De anima"', 'work: "De anima"\n      chunk_id: nope', 1),
        encoding="utf-8",
    )
    assert cmd_refs_load_spec(_args(db_path, spec_path, dry_run=False)) == 1
    err = capsys.readouterr().err
    assert "references[0] error: unknown target_chunk_id 'nope'" in err
    assert "inserted=1, skipped=0, errors=1" in err
