"""Batch 14j — refs rule coverage (#522, #794, and #521's presocratic half)."""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path

import pytest
from conftest import make_chunk

from minerva import store
from minerva.cli.index_cmd import cmd_index
from minerva.refs import rules as refs_rules
from minerva.refs.rules import ChunkInfo, apply_rules_to_chunk, iter_chunks_for_rules
from minerva.refs.rules.loader import load_author_rules_from_yaml, spec_path_for_author


def _chunk(author: str, text: str, *, lang: str, section: str | None = None, speaker=None):
    return ChunkInfo(
        chunk_id="t1",
        author=author,
        work="w",
        lang=lang,
        section=section,
        text=text,
        speaker=speaker,
    )


def _targets(chunk: ChunkInfo) -> list[tuple[str, str]]:
    return sorted((c.target_author, c.reference_type) for c in apply_rules_to_chunk(chunk))


# ── #522: speaker reaches the rules ────────────────────────────────


def test_chunk_info_speaker_defaults_to_none() -> None:
    chunk = ChunkInfo(chunk_id="x", author="A", work="w", lang="fra", section=None, text="t")
    assert chunk.speaker is None


def test_iter_chunks_for_rules_carries_speaker(tmp_path: Path) -> None:
    db = tmp_path / "scan.sqlite"
    jsonl = tmp_path / "seed.jsonl"
    seed = [
        make_chunk(chunk_id="obj", author="Descartes", lang="fra", speaker="Hobbes", text="t1"),
        make_chunk(chunk_id="rep", author="Descartes", lang="fra", speaker=None, text="t2"),
    ]
    jsonl.write_text("\n".join(json.dumps(c) for c in seed))
    cmd_index(argparse.Namespace(db=db, input=jsonl, reset=False))
    conn = store.open_db(db)
    try:
        got = {c.chunk_id: c.speaker for c in iter_chunks_for_rules(conn)}
    finally:
        conn.close()
    assert got == {"obj": "Hobbes", "rep": None}


# ── #522: Descartes's replies inside the Third Objections ──────────

_REPLY = "Les raisons de douter qui sont ici reçues pour vraies par ce philosophe."


def test_untagged_third_objections_chunk_disputes_hobbes() -> None:
    chunk = _chunk("Descartes", _REPLY, lang="fra", section="Obj. III, ¶ 2")
    cands = [c for c in apply_rules_to_chunk(chunk) if c.target_author == "Hobbes"]
    assert len(cands) == 1
    cand = cands[0]
    assert cand.reference_type == "disputes"
    assert cand.source_method == "rule_strong"
    assert cand.source_span_start is None
    assert cand.source_span_end is None


@pytest.mark.parametrize(
    ("section", "speaker"),
    [
        ("Obj. III, ¶ 1", "Hobbes"),  # Hobbes's own words, hosted here
        ("Obj. II, ¶ 3", None),  # a prefix of "Obj. III"
        ("Obj. IV, ¶ 9", None),
        ("Obj. VI, ¶ 10", None),  # relays others' questions; measured, not widened
        (None, None),
    ],
)
def test_hobbes_reply_rule_fires_nowhere_else(section, speaker) -> None:
    chunk = _chunk("Descartes", _REPLY, lang="fra", section=section, speaker=speaker)
    assert "Hobbes" not in {c.target_author for c in apply_rules_to_chunk(chunk)}


# ── #794: two Gobineau rules that cannot fire ──────────────────────


def test_gobineau_never_firing_rules_are_gone() -> None:
    rules = load_author_rules_from_yaml(spec_path_for_author("Gobineau"), prefix="gobineau")
    names = {r.name for r in rules}
    assert "gobineau_boulainvilliers" not in names
    assert "gobineau_hegel" not in names
    assert "gobineau_tacitus" in names


# ── #521: the presocratic fragment sets ────────────────────────────

_CITATION_FREE = (
    "Empedocles",
    "Parmenides",
    "Anaxagoras",
    "Diogenes of Apollonia",
    "Melissus",
    "Zeno of Elea",
    "Anaximenes",
)


@pytest.mark.parametrize("author", _CITATION_FREE)
def test_citation_free_presocratic_has_an_empty_module(author: str) -> None:
    module = "minerva.refs.rules." + author.lower().replace(" ", "_")
    assert importlib.util.find_spec(module) is not None
    refs_rules._AUTHOR_RULES_CACHE.pop(author, None)
    assert refs_rules._rules_for_author(author) == ()


def test_heraclitus_b40_names_four_predecessors_in_greek() -> None:
    text = (
        "πολυμαθίη νόον ἔχειν οὐ διδάσκει: Ἡσίοδον γὰρ ἂν ἐδίδαξε καὶ Πυθαγόρην "
        "αὖτίς τε Ξενοφάνεά τε καὶ Ἑκαταῖον."
    )
    got = {a for a, _ in _targets(_chunk("Heraclitus", text, lang="grc"))}
    assert got == {"Hesiod", "Pythagoras", "Xenophanes", "Hecataeus"}


def test_heraclitus_names_homer_in_german() -> None:
    text = "Homer verdiente aus den Preiswettkämpfen verwiesen und mit Ruten gestrichen zu werden."
    assert {a for a, _ in _targets(_chunk("Heraclitus", text, lang="deu"))} == {"Homer"}


def test_heraclitus_ignores_latin_script_apparatus_on_greek_chunks() -> None:
    # Diels's German apparatus rides inline on the grc chunks (22 B 67).
    text = "als Wächter der Menschen (Hesiod W.u. T.107). Vgl. Homer und Pythagoras."
    assert _targets(_chunk("Heraclitus", text, lang="grc")) == []


def test_xenophanes_b11_names_homer_and_hesiod() -> None:
    text = "Alles haben Homer und Hesiod den Göttern angehängt, was nur bei Menschen Schimpf ist."
    got = {a for a, _ in _targets(_chunk("Xenophanes", text, lang="deu"))}
    assert got == {"Homer", "Hesiod"}


def test_xenophanes_skips_self_mention_and_greek_apparatus() -> None:
    assert _targets(_chunk("Xenophanes", "So sprach Xenophanes.", lang="deu")) == []
    text = "Er wehrt die Rezitation von Hesiods Theog. u. dgl. Epen ab"
    assert _targets(_chunk("Xenophanes", text, lang="grc")) == []
