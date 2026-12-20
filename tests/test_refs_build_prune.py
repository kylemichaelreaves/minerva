"""`refs build --prune` (#810): remove what the rules stopped emitting.

`upsert_candidate` only inserts or refreshes, so a corrected rule's old
wrong rows stayed in `cross_references` indefinitely, still `auto` and
still confident: 70 of 4,145 scripture-locator rows on the live index
(2026-12-19), from fixes that had landed months before.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from minerva.cli import build_parser
from minerva.cli.refs.build import cmd_refs_build
from minerva.refs import rules as refs_rules
from minerva.refs import schema as refs_schema


def _cand(form: str, chunk_id: str = "rep-509d") -> refs_rules.Candidate:
    return refs_rules.Candidate(
        source_chunk_id=chunk_id,
        source_span_start=None,
        source_span_end=None,
        source_form_snapshot=form,
        target_author="Aristotle",
        target_work="Nicomachean Ethics",
        target_locator=None,
        reference_type="cites",
        confidence=0.9,
        source_method="rule_strong",
    )


@pytest.fixture
def rules_emit(populated_db: sqlite3.Connection, monkeypatch) -> dict[str, list]:
    emissions: dict[str, list] = {}
    monkeypatch.setattr(refs_rules, "_rules_for_author", lambda author: ("stub",))
    monkeypatch.setattr(
        refs_rules, "apply_rules_to_chunk", lambda chunk: emissions.get(chunk.chunk_id, [])
    )
    return emissions


def _seed(conn: sqlite3.Connection, form: str, **over: object) -> int:
    rid = refs_rules.insert_candidate(conn, _cand(form))
    assert rid is not None
    if over:
        sets = ", ".join(f"{k} = ?" for k in over)
        conn.execute(f"UPDATE cross_references SET {sets} WHERE id = ?", (*over.values(), rid))
    conn.commit()
    return rid


def _run(db_path: Path, *extra: str) -> int:
    args = build_parser().parse_args(
        ["refs", "build", "--db", str(db_path), "--source-author", "Plato", "--rescan-all", *extra]
    )
    return cmd_refs_build(args)


def _state(conn: sqlite3.Connection) -> dict[str, tuple[object, ...]]:
    return {
        r[0]: tuple(r[1:])
        for r in conn.execute(
            "SELECT source_form_snapshot, curator_status, curator_note FROM cross_references"
        )
    }


def test_a_rule_row_the_rules_stopped_emitting_is_deleted(
    populated_db, rules_emit, db_path, capsys
) -> None:
    _seed(populated_db, "kept")
    _seed(populated_db, "gone")
    rules_emit["rep-509d"] = [_cand("kept")]

    assert _run(db_path, "--prune") == 0

    assert set(_state(populated_db)) == {"kept"}
    assert "pruned 1 deleted, 0 rejected" in capsys.readouterr().out


def test_without_prune_nothing_is_removed(populated_db, rules_emit, db_path) -> None:
    _seed(populated_db, "gone")
    assert _run(db_path) == 0
    assert set(_state(populated_db)) == {"gone"}


def test_a_verified_row_is_rejected_and_keeps_its_note(populated_db, rules_emit, db_path) -> None:
    _seed(
        populated_db,
        "judged",
        source_method="rule+embed+llm",
        curated_by="llm",
        curator_note="the judge's note",
    )

    assert _run(db_path, "--prune") == 0

    (status, note) = _state(populated_db)["judged"]
    assert status == "rejected"
    assert note is not None and note.endswith("the judge's note") and "#810" in note


@pytest.mark.parametrize(
    "over",
    [
        {"curated_by": "human"},
        {"curator_status": "approved"},
        {"curator_status": "manual", "source_method": "manual"},
        # Pass B's, not the rules': no form.
        {"source_form_snapshot": None, "source_method": "embed_only"},
    ],
    ids=["human", "approved", "manual", "pass-b"],
)
def test_rows_the_rules_do_not_own_are_left_alone(populated_db, rules_emit, db_path, over) -> None:
    rid = _seed(populated_db, "other", **over)
    before = populated_db.execute("SELECT * FROM cross_references WHERE id = ?", (rid,)).fetchone()

    assert _run(db_path, "--prune") == 0

    after = populated_db.execute("SELECT * FROM cross_references WHERE id = ?", (rid,)).fetchone()
    assert tuple(after) == tuple(before)


def test_an_already_rejected_row_is_not_touched(populated_db, rules_emit, db_path) -> None:
    rid = _seed(populated_db, "judged", curator_status="rejected", curated_by="llm")
    before = tuple(
        populated_db.execute("SELECT * FROM cross_references WHERE id = ?", (rid,)).fetchone()
    )
    assert _run(db_path, "--prune") == 0
    assert (
        tuple(
            populated_db.execute("SELECT * FROM cross_references WHERE id = ?", (rid,)).fetchone()
        )
        == before
    )


def test_only_scanned_chunks_are_pruned(populated_db, rules_emit, db_path) -> None:
    # ne-1097b is Aristotle's; the run is scoped to Plato.
    target = refs_schema.ensure_target(
        populated_db, canonical_author="Aristotle", canonical_work="Nicomachean Ethics"
    )
    refs_schema.insert_cross_reference(
        populated_db,
        source_chunk_id="ne-1097b",
        target_id=target.id,
        reference_type="cites",
        source_form_snapshot="elsewhere",
        confidence=0.9,
        source_method="rule_strong",
        curator_status="auto",
    )
    populated_db.commit()

    assert _run(db_path, "--prune") == 0
    assert set(_state(populated_db)) == {"elsewhere"}


def test_prune_is_a_rules_flag(db_path, capsys) -> None:
    args = build_parser().parse_args(
        ["refs", "build", "--db", str(db_path), "--strategy", "llm-verify", "--prune"]
    )
    assert cmd_refs_build(args) == 2
    assert "--prune" in capsys.readouterr().err


def test_an_unrecorded_row_at_a_site_still_emitted_is_left_alone(
    populated_db, rules_emit, db_path, capsys
) -> None:
    # Verified before migration 0042 and not restamped: the rule still
    # fires at its site, but whether as this row's emission is unknown.
    rid = _seed(
        populated_db,
        "site",
        reference_type="disputes",
        emitted_reference_type=None,
        source_method="rule+embed+llm",
        curated_by="llm",
    )
    rules_emit["rep-509d"] = [_cand("site")]

    assert _run(db_path, "--prune") == 0

    status = populated_db.execute(
        "SELECT curator_status FROM cross_references WHERE id = ?", (rid,)
    ).fetchone()[0]
    assert status == "auto"
    assert "1 rule rows with no recorded emission" in capsys.readouterr().out


def test_an_unrecorded_row_whose_site_nothing_emits_is_pruned(
    populated_db, rules_emit, db_path
) -> None:
    # No candidate at its target, form and phrase: absent whatever its
    # type or chunk once were.
    _seed(
        populated_db,
        "gone",
        emitted_reference_type=None,
        source_method="rule+embed+llm",
        curated_by="llm",
    )

    assert _run(db_path, "--prune") == 0

    assert _state(populated_db)["gone"][0] == "rejected"
