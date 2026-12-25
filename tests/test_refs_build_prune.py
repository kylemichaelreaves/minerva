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
    assert note is not None
    assert note.endswith("the judge's note")
    assert "#810" in note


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


# --- #1022: a rule fix that only moves a row's matched form re-keys it ---


def _spanned(
    form: str, start: int, end: int, *, work: str = "Nicomachean Ethics", locator: str | None = None
) -> refs_rules.Candidate:
    return refs_rules.Candidate(
        source_chunk_id="rep-509d",
        source_span_start=start,
        source_span_end=end,
        source_form_snapshot=form,
        target_author="Aristotle",
        target_work=work,
        target_locator=locator,
        reference_type="cites",
        confidence=0.9,
        source_method="rule_strong",
    )


def _seed_verified(conn: sqlite3.Connection, cand: refs_rules.Candidate) -> int:
    rid = refs_rules.insert_candidate(conn, cand)
    assert rid is not None
    conn.execute(
        "UPDATE cross_references SET source_method = 'rule+embed+llm', curated_by = 'llm', "
        "confidence = 0.93, curator_note = 'the judge''s note' WHERE id = ?",
        (rid,),
    )
    conn.commit()
    return rid


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    return [
        tuple(r)
        for r in conn.execute(
            "SELECT id, source_form_snapshot, source_span_start, source_span_end, "
            "       curator_status, source_method, curator_note "
            "FROM cross_references ORDER BY id"
        )
    ]


def test_a_widened_form_keeps_the_verified_row_and_its_verdict(
    populated_db, rules_emit, db_path, capsys
) -> None:
    # 86376: 'Corinth. cap. 7 v. 40' became '1 ad Corinth. cap. 7 v. 40',
    # same verse, same target chunk. It was rejected and re-inserted
    # unverified, and a paid call restored it.
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    rules_emit["rep-509d"] = [_spanned("1 ad Corinth. 7", 5, 20)]

    assert _run(db_path, "--prune") == 0

    assert _rows(populated_db) == [
        (rid, "1 ad Corinth. 7", 5, 20, "auto", "rule+embed+llm", "the judge's note")
    ]
    assert "1 re-keyed" in capsys.readouterr().out


def test_a_re_keyed_row_is_matched_on_the_next_run(populated_db, rules_emit, db_path) -> None:
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    rules_emit["rep-509d"] = [_spanned("1 ad Corinth. 7", 5, 20)]
    assert _run(db_path, "--prune") == 0
    before = _rows(populated_db)

    assert _run(db_path, "--prune") == 0

    assert _rows(populated_db) == before
    assert before[0][0] == rid


def test_an_unverified_rule_row_is_re_keyed_rather_than_deleted(
    populated_db, rules_emit, db_path
) -> None:
    rid = refs_rules.insert_candidate(populated_db, _spanned("Corinth. 7", 10, 20))
    populated_db.commit()
    rules_emit["rep-509d"] = [_spanned("1 ad Corinth. 7", 5, 20)]

    assert _run(db_path, "--prune") == 0

    assert [(r[0], r[1]) for r in _rows(populated_db)] == [(rid, "1 ad Corinth. 7")]


@pytest.mark.parametrize(
    "new",
    [
        # 86293 → 86491: 'Petr.' read as 1 Peter, then as 2 Peter. A new
        # target is a new citation; the old verdict was on the wrong one.
        _spanned("2 Petr. 2", 5, 20, work="Eudemian Ethics"),
        # Same work, another locator: a different passage.
        _spanned("Corinth. 7-8", 10, 22, locator="1097b"),
        # Same target elsewhere in the chunk: a second citation, not a move.
        _spanned("Cor. 7", 40, 50),
        # No span: nothing says where on the chunk it reads.
        _cand("1 ad Corinth. 7"),
    ],
    ids=["other-target", "other-locator", "no-overlap", "no-span"],
)
def test_a_changed_citation_is_still_rejected_and_inserted(
    populated_db, rules_emit, db_path, new
) -> None:
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    rules_emit["rep-509d"] = [new]

    assert _run(db_path, "--prune") == 0

    rows = _rows(populated_db)
    assert [(r[0], r[4]) for r in rows] == [(rid, "rejected"), (rows[1][0], "auto")]
    assert rows[1][1] == new.source_form_snapshot


def test_two_candidates_over_one_old_row_re_key_neither(populated_db, rules_emit, db_path) -> None:
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    rules_emit["rep-509d"] = [
        _spanned("1 ad Corinth. 7", 5, 20),
        _spanned("Corinth. 7 v. 40", 10, 26),
    ]

    assert _run(db_path, "--prune") == 0

    rows = _rows(populated_db)
    assert rows[0][0] == rid
    assert rows[0][4] == "rejected"
    assert sorted(r[1] for r in rows[1:]) == ["1 ad Corinth. 7", "Corinth. 7 v. 40"]


def test_a_plain_build_re_keys_too(populated_db, rules_emit, db_path, capsys) -> None:
    # #1025: a plain build used to insert an unjudged copy beside it.
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    rules_emit["rep-509d"] = [_spanned("1 ad Corinth. 7", 5, 20)]

    assert _run(db_path) == 0

    assert [(r[0], r[1], r[4]) for r in _rows(populated_db)] == [(rid, "1 ad Corinth. 7", "auto")]
    assert "1 re-keyed" in capsys.readouterr().out


def test_a_plain_build_keeps_a_row_it_cannot_re_key(populated_db, rules_emit, db_path) -> None:
    # Two candidates over one row is ambiguous; only --prune may remove it.
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    rules_emit["rep-509d"] = [_spanned("1 ad Corinth. 7", 5, 20), _spanned("ad Corinth. 7", 7, 20)]

    assert _run(db_path) == 0

    rows = _rows(populated_db)
    assert len(rows) == 3
    assert (rid, "Corinth. 7", "auto") in [(r[0], r[1], r[4]) for r in rows]


@pytest.mark.parametrize("over", [{"curator_status": "approved"}, {"curated_by": "human"}])
def test_a_plain_build_never_re_keys_a_curated_row(
    populated_db, rules_emit, db_path, over: dict[str, str]
) -> None:
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    column, value = next(iter(over.items()))
    populated_db.execute(f"UPDATE cross_references SET {column} = ? WHERE id = ?", (value, rid))
    populated_db.commit()
    rules_emit["rep-509d"] = [_spanned("1 ad Corinth. 7", 5, 20)]

    assert _run(db_path) == 0

    assert (rid, "Corinth. 7") in [(r[0], r[1]) for r in _rows(populated_db)]


def test_refresh_only_prune_re_keys_too(populated_db, rules_emit, db_path, capsys) -> None:
    # Refresh-only inserts nothing, so without the re-key the verdict
    # would be rejected with no row left to carry the citation.
    rid = _seed_verified(populated_db, _spanned("Corinth. 7", 10, 20))
    rules_emit["rep-509d"] = [_spanned("1 ad Corinth. 7", 5, 20), _spanned("Cor. 9", 60, 66)]

    assert _run(db_path, "--prune", "--refresh-only") == 0

    assert [(r[0], r[1], r[4]) for r in _rows(populated_db)] == [(rid, "1 ad Corinth. 7", "auto")]
    out = capsys.readouterr().out
    assert "1 unmatched (not inserted)" in out
    assert "1 re-keyed" in out
