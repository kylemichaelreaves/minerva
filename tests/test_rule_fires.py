"""The gate on refs rules that never match anything (#1015)."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import rule_fires as rf  # noqa: E402

COMPILED = {"Hobbes": {"fingerprint": "f1", "rules": ["hobbes_plato", "hobbes_x"]}}


def _snapshot(**fires: int) -> dict:
    return {
        "Hobbes": {
            "fingerprint": "f1",
            "chunks": 2,
            "chars": 20,
            "fires": {"hobbes_plato": 3, "hobbes_x": 0, **fires},
        }
    }


LISTED = {"silent_rules": {"Hobbes|hobbes_x": "OCR"}}


def test_a_listed_silent_rule_passes() -> None:
    assert rf.validate_snapshot(_snapshot(), LISTED, COMPILED) == []


def test_an_unlisted_silent_rule_fails() -> None:
    (err,) = rf.validate_snapshot(_snapshot(), {}, COMPILED)
    assert "Hobbes|hobbes_x" in err
    assert "never matches" in err


def test_a_listed_rule_that_fires_is_stale() -> None:
    (err,) = rf.validate_snapshot(_snapshot(hobbes_x=1), LISTED, COMPILED)
    assert "Hobbes|hobbes_x" in err
    assert "now matches" in err


def test_a_listed_rule_that_no_longer_exists_is_stale() -> None:
    manifest = {"silent_rules": {**LISTED["silent_rules"], "Hobbes|gone": "x"}}
    (err,) = rf.validate_snapshot(_snapshot(), manifest, COMPILED)
    assert "Hobbes|gone" in err
    assert "no such rule" in err


def test_a_listed_rule_needs_a_reason() -> None:
    (err,) = rf.validate_snapshot(_snapshot(), {"silent_rules": {"Hobbes|hobbes_x": ""}}, COMPILED)
    assert "reason" in err


@pytest.mark.parametrize(
    "compiled",
    [
        {"Hobbes": {"fingerprint": "f2", "rules": ["hobbes_plato", "hobbes_x"]}},
        {**COMPILED, "Locke": {"fingerprint": "f", "rules": ["locke_plato"]}},
        {},
    ],
    ids=["edited rules", "new author", "author without rules"],
)
def test_a_snapshot_that_predates_the_rules_fails(compiled: dict) -> None:
    errs = rf.validate_snapshot(_snapshot(), LISTED, compiled)
    assert any("make generate-authors" in e for e in errs)


@pytest.fixture
def db(tmp_path: Path) -> Path:
    path = tmp_path / "i.sqlite"
    conn = sqlite3.connect(path)
    conn.executescript(
        "CREATE TABLE chunks_full (chunk_id, author, work, lang, section, text, speaker);"
        "INSERT INTO chunks_full VALUES"
        " ('a','Hobbes','W','eng',NULL,'as Plato says, Plato',NULL),"
        " ('b','Homer','W','grc',NULL,'x',NULL);"
    )
    conn.commit()
    conn.close()
    return path


def test_the_snapshot_counts_matches_per_rule(db: Path) -> None:
    with sqlite3.connect(db) as conn:
        snap = rf.build_snapshot(conn)
    assert set(snap) == {"Hobbes"}  # Homer has no rules
    fires = snap["Hobbes"]["fires"]
    assert sum(fires.values()) == 2
    assert fires["hobbes_schoolmen"] == 0
    assert (snap["Hobbes"]["chunks"], snap["Hobbes"]["chars"]) == (1, 20)


def test_text_that_changed_since_the_snapshot_is_drift(db: Path) -> None:
    with sqlite3.connect(db) as conn:
        snap = rf.build_snapshot(conn)
        assert rf.snapshot_drift(conn, snap) == []
        conn.execute("UPDATE chunks_full SET text = text || '!' WHERE chunk_id = 'a'")
        (err,) = rf.snapshot_drift(conn, snap)
    assert "Hobbes" in err
    assert "make generate-authors" in err


def test_the_snapshot_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    rf.write_snapshot(_snapshot(), path)
    assert rf.load_snapshot(path) == _snapshot()
