"""The rules pass dedups on what a rule *emitted*, not on what a verifier
made of it (#801).

llm-verify rewrites ``reference_type`` and embed-verify Pass A rewrites
``target_chunk_id``. Both were part of ``upsert_candidate``'s dedup key, so
the next rescan's candidate matched nothing and inserted a duplicate next to
the verified row: 579 groups and 1,730 surplus rows on the live index, and
119 more on the next full rescan (2026-12-19).
"""

from __future__ import annotations

import sqlite3

import pytest

from minerva.refs import emitted_key, llm_verify
from minerva.refs import rules as refs_rules
from minerva.refs import schema as refs_schema


def _cand(chunk_id: str = "rep-509d", **over: object) -> refs_rules.Candidate:
    fields: dict[str, object] = {
        "source_chunk_id": chunk_id,
        "source_span_start": 0,
        "source_span_end": 8,
        "source_form_snapshot": "Conceive",
        "target_author": "Aristotle",
        "target_work": "Nicomachean Ethics",
        "target_locator": None,
        "reference_type": "cites",
        "confidence": 0.85,
        "source_method": "rule_weak",
    }
    fields.update(over)
    return refs_rules.Candidate(**fields)  # type: ignore[arg-type]


def _rows(conn: sqlite3.Connection) -> list[tuple[object, ...]]:
    return [
        tuple(r)
        for r in conn.execute(
            "SELECT id, reference_type, target_chunk_id, emitted_reference_type, "
            "       emitted_target_chunk_id FROM cross_references ORDER BY id"
        )
    ]


def _llm_retype(conn: sqlite3.Connection, row_id: int, new_type: str) -> None:
    """The write llm-verify makes when it promotes a row with another type."""
    row = conn.execute(
        "SELECT id, reference_type, confidence FROM cross_references WHERE id = ?", (row_id,)
    ).fetchone()
    unit = [{"id": row[0], "reference_type": row[1], "confidence": row[2]}]
    llm_verify._apply_verdicts(
        conn,
        unit,
        [{"id": row_id, "references": True, "type": new_type, "confidence": 0.9}],
        "judge-1",
    )


class TestDedupFollowsTheEmission:
    def test_a_new_row_records_what_the_rule_emitted(
        self, populated_db: sqlite3.Connection
    ) -> None:
        rid = refs_rules.insert_candidate(populated_db, _cand(target_chunk_id="ne-1097b"))
        assert _rows(populated_db) == [(rid, "cites", "ne-1097b", "cites", "ne-1097b")]

    def test_a_row_llm_retyped_still_matches_its_rule(
        self, populated_db: sqlite3.Connection
    ) -> None:
        rid = refs_rules.insert_candidate(populated_db, _cand())
        assert rid is not None
        _llm_retype(populated_db, rid, "disputes")

        again = refs_rules.insert_candidate(populated_db, _cand())

        assert again is None
        assert _rows(populated_db) == [(rid, "disputes", None, "cites", None)]

    def test_a_row_rebound_by_embed_verify_still_matches_its_rule(
        self, populated_db: sqlite3.Connection
    ) -> None:
        rid = refs_rules.insert_candidate(populated_db, _cand())
        assert rid is not None
        # Pass A's lexical branch pins the verse the quotation was found in.
        populated_db.execute(
            "UPDATE cross_references SET target_chunk_id = 'ne-1097b', "
            "source_method = 'rule+embed' WHERE id = ?",
            (rid,),
        )

        assert refs_rules.insert_candidate(populated_db, _cand()) is None
        assert _rows(populated_db) == [(rid, "cites", "ne-1097b", "cites", None)]

    def test_a_retyped_row_does_not_absorb_a_candidate_of_its_new_type(
        self, populated_db: sqlite3.Connection
    ) -> None:
        # The live type is the verifier's; a rule that genuinely emits
        # `disputes` at the same site is a different emission.
        rid = refs_rules.insert_candidate(populated_db, _cand())
        assert rid is not None
        _llm_retype(populated_db, rid, "disputes")

        other = refs_rules.insert_candidate(populated_db, _cand(reference_type="disputes"))

        assert other is not None
        assert other != rid

    def test_a_row_with_no_recorded_emission_matches_on_its_live_columns(
        self, populated_db: sqlite3.Connection
    ) -> None:
        # A row verified before migration 0042: what its rule emitted is
        # unknown, so it dedups exactly as it did before.
        rid = refs_rules.insert_candidate(populated_db, _cand())
        populated_db.execute(
            "UPDATE cross_references SET emitted_reference_type = NULL, "
            "emitted_target_chunk_id = NULL WHERE id = ?",
            (rid,),
        )

        assert refs_rules.insert_candidate(populated_db, _cand()) is None
        assert len(_rows(populated_db)) == 1


# ════════════════════════════════════════════════════════════════════
# Repairing rows verified before migration 0042
# ════════════════════════════════════════════════════════════════════


def _forget_emission(conn: sqlite3.Connection, rid: int) -> None:
    """Put a row in the state migration 0042 leaves a verified row in."""
    conn.execute(
        "UPDATE cross_references SET emitted_reference_type = NULL, "
        "emitted_target_chunk_id = NULL WHERE id = ?",
        (rid,),
    )


def _emitted(conn: sqlite3.Connection, rid: int) -> tuple[object, object]:
    row = conn.execute(
        "SELECT emitted_reference_type, emitted_target_chunk_id FROM cross_references WHERE id = ?",
        (rid,),
    ).fetchone()
    return tuple(row)


@pytest.fixture
def rules_emit(monkeypatch: pytest.MonkeyPatch) -> dict[str, list[refs_rules.Candidate]]:
    """Make "today's rules" emit exactly what the test puts in the dict."""
    emissions: dict[str, list[refs_rules.Candidate]] = {}
    monkeypatch.setattr(refs_rules, "_rules_for_author", lambda author: ("stub",))
    monkeypatch.setattr(
        refs_rules, "apply_rules_to_chunk", lambda chunk: emissions.get(chunk.chunk_id, [])
    )
    return emissions


class TestRestamp:
    def test_a_retyped_row_gets_the_emission_its_rule_makes_today(
        self, populated_db: sqlite3.Connection, rules_emit
    ) -> None:
        rid = refs_rules.insert_candidate(populated_db, _cand())
        assert rid is not None
        _llm_retype(populated_db, rid, "disputes")
        _forget_emission(populated_db, rid)
        rules_emit["rep-509d"] = [_cand()]

        stats = emitted_key.restamp(populated_db)

        assert _emitted(populated_db, rid) == ("cites", None)
        assert stats.from_rules == 1

    def test_a_former_pass_b_row_is_stamped_as_pass_b_emits(
        self, populated_db: sqlite3.Connection, rules_emit
    ) -> None:
        # Pass B emits `alludes` pinned to one target chunk, with no form,
        # phrase or span — and Pass A never rebinds such a row.
        rid = refs_rules.insert_candidate(
            populated_db,
            _cand(
                source_span_start=None,
                source_span_end=None,
                source_form_snapshot=None,
                target_work="",
                reference_type="alludes",
                source_method="embed_only",
                target_chunk_id="ne-1097b",
            ),
        )
        assert rid is not None
        _llm_retype(populated_db, rid, "quotes")
        _forget_emission(populated_db, rid)

        stats = emitted_key.restamp(populated_db)

        assert _emitted(populated_db, rid) == ("alludes", "ne-1097b")
        assert stats.from_pass_b == 1

    def test_a_row_its_rules_no_longer_emit_stays_unrecorded(
        self, populated_db: sqlite3.Connection, rules_emit
    ) -> None:
        rid = refs_rules.insert_candidate(populated_db, _cand())
        assert rid is not None
        _forget_emission(populated_db, rid)

        stats = emitted_key.restamp(populated_db)

        assert _emitted(populated_db, rid) == (None, None)
        assert stats.unmatched == 1

    def test_two_emissions_at_one_site_are_left_unrecorded(
        self, populated_db: sqlite3.Connection, rules_emit
    ) -> None:
        rid = refs_rules.insert_candidate(populated_db, _cand())
        assert rid is not None
        _forget_emission(populated_db, rid)
        rules_emit["rep-509d"] = [_cand(), _cand(reference_type="quotes")]

        stats = emitted_key.restamp(populated_db)

        assert _emitted(populated_db, rid) == (None, None)
        assert stats.ambiguous == 1

    def test_a_recorded_emission_is_not_rewritten(
        self, populated_db: sqlite3.Connection, rules_emit
    ) -> None:
        rid = refs_rules.insert_candidate(populated_db, _cand())
        assert rid is not None
        rules_emit["rep-509d"] = [_cand(reference_type="quotes")]

        stats = emitted_key.restamp(populated_db)

        assert _emitted(populated_db, rid) == ("cites", None)
        assert stats == emitted_key.RestampStats()


def _insert_raw(conn: sqlite3.Connection, **over: object) -> int:
    """A row as an earlier, duplicating rescan left it."""
    target = refs_schema.ensure_target(
        conn, canonical_author="Aristotle", canonical_work="Nicomachean Ethics"
    )
    fields: dict[str, object] = {
        "source_chunk_id": "rep-509d",
        "target_id": target.id,
        "reference_type": "cites",
        "source_form_snapshot": "Conceive",
        "confidence": 0.85,
        "source_method": "rule_weak",
        "curator_status": "auto",
    }
    curated_by = over.pop("curated_by", None)
    fields.update(over)
    rid = refs_schema.insert_cross_reference(conn, **fields)  # type: ignore[arg-type]
    conn.execute("UPDATE cross_references SET curated_by = ? WHERE id = ?", (curated_by, rid))
    return rid


def _ids(conn: sqlite3.Connection) -> list[int]:
    return [r[0] for r in conn.execute("SELECT id FROM cross_references ORDER BY id")]


class TestMerge:
    def test_a_group_keeps_its_verified_row(self, populated_db: sqlite3.Connection) -> None:
        twin = _insert_raw(populated_db)
        verified = _insert_raw(
            populated_db,
            reference_type="disputes",
            source_method="rule+embed+llm",
            curated_by="llm",
        )
        populated_db.execute(
            "UPDATE cross_references SET emitted_reference_type = 'cites' WHERE id = ?",
            (verified,),
        )

        stats = emitted_key.merge_duplicates(populated_db)

        assert _ids(populated_db) == [verified]
        assert (stats.groups, stats.deleted) == (1, 1)
        assert twin not in _ids(populated_db)

    def test_identical_verified_copies_keep_the_oldest(
        self, populated_db: sqlite3.Connection
    ) -> None:
        ids = [
            _insert_raw(populated_db, source_method="rule+embed+llm", curated_by="llm")
            for _ in range(3)
        ]

        emitted_key.merge_duplicates(populated_db)

        assert _ids(populated_db) == ids[:1]

    def test_a_human_verdict_is_never_deleted(self, populated_db: sqlite3.Connection) -> None:
        human = [
            _insert_raw(populated_db, curator_status="approved", curated_by="human")
            for _ in range(2)
        ]
        _insert_raw(populated_db, source_method="rule+embed+llm", curated_by="llm")

        stats = emitted_key.merge_duplicates(populated_db)

        assert _ids(populated_db) == human
        assert stats.deleted == 1

    def test_disagreeing_verdicts_are_counted(self, populated_db: sqlite3.Connection) -> None:
        _insert_raw(populated_db, source_method="rule+embed+llm", curated_by="llm")
        _insert_raw(
            populated_db,
            source_method="rule+embed+llm",
            curator_status="rejected",
            curated_by="llm",
        )

        stats = emitted_key.merge_duplicates(populated_db)

        assert stats.conflicting == 1

    def test_rows_with_no_recorded_emission_are_not_merged(
        self, populated_db: sqlite3.Connection
    ) -> None:
        ids = [_insert_raw(populated_db) for _ in range(2)]
        for rid in ids:
            _forget_emission(populated_db, rid)

        assert emitted_key.merge_duplicates(populated_db).deleted == 0
        assert _ids(populated_db) == ids


class TestUnboundLocator:
    """A citation with no target chunk is told apart by its verse (#1052)."""

    def test_a_re_read_verse_is_a_new_row(self, populated_db: sqlite3.Connection) -> None:
        old = refs_rules.insert_candidate(populated_db, _cand(target_locator="1Macc 4:3"))
        again = refs_rules.upsert_candidate(populated_db, _cand(target_locator="1Macc 4:3"))
        new = refs_rules.upsert_candidate(populated_db, _cand(target_locator="1Macc 4"))

        assert again == ("unchanged", old)
        assert new[0] == "inserted"

    def test_a_row_with_no_recorded_locator_still_matches(
        self, populated_db: sqlite3.Connection
    ) -> None:
        old = refs_rules.insert_candidate(populated_db, _cand())

        assert refs_rules.upsert_candidate(populated_db, _cand(target_locator="1Macc 4")) == (
            "unchanged",
            old,
        )

    def test_a_bound_row_is_matched_by_its_chunk(self, populated_db: sqlite3.Connection) -> None:
        old = refs_rules.insert_candidate(
            populated_db, _cand(target_chunk_id="ne-1097b", target_locator="1097b")
        )

        assert refs_rules.upsert_candidate(
            populated_db, _cand(target_chunk_id="ne-1097b", target_locator="1097b1")
        ) == ("unchanged", old)

    def test_two_verses_are_not_merged_as_copies(self, populated_db: sqlite3.Connection) -> None:
        a = _insert_raw(populated_db, target_locator="1Macc 4:3")
        b = _insert_raw(populated_db, target_locator="1Macc 4")
        c = _insert_raw(populated_db, target_locator="1Macc 4")

        stats = emitted_key.merge_duplicates(populated_db)

        assert _ids(populated_db) == [a, b]
        assert (stats.groups, stats.deleted) == (1, 1), c
