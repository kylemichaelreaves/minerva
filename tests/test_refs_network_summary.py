"""``network_summary`` — filters, pair rankings, heatmap and method split.

The payload's key set is pinned in ``test_api_contract.py``.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from conftest import make_chunk

from minerva import store
from minerva.refs import schema as refs_schema
from minerva.refs.network_queries import network_summary

SOURCES = [("hegel", "Hegel"), ("kant", "Kant"), ("vulgate", "Vulgate")]


@pytest.fixture
def network_db(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    jsonl = tmp_path / "chunks.jsonl"
    jsonl.write_text(
        "\n".join(
            json.dumps(
                make_chunk(
                    chunk_id=corpus,
                    corpus=corpus,
                    author=author,
                    work=f"{author} work",
                    book="Matthew" if corpus == "vulgate" else None,
                    text=f"Text of {author}.",
                )
            )
            for corpus, author in SOURCES
        )
    )
    conn = store.open_db(tmp_path / "network.sqlite")
    store.insert_chunks(conn, jsonl)
    yield conn
    conn.close()


def _cite(conn, source: str, author: str, work: str, n: int = 1, **over) -> None:
    target = refs_schema.ensure_target(conn, canonical_author=author, canonical_work=work)
    for i in range(n):
        fields = {"source_method": "rule_weak", "curator_status": "auto", **over}
        refs_schema.insert_cross_reference(
            conn,
            source_chunk_id=source,
            target_id=target.id,
            reference_type="cites",
            source_form_snapshot=f"{author} {work} {i}",
            confidence=0.8,
            **fields,
        )
    conn.commit()


def _pairs(body: dict, ranking: str = "all") -> list[tuple[str, str, int]]:
    return [(p["src"], p["tgt"], p["n"]) for p in body["top_pairs"][ranking]]


def test_filters_narrow_the_counted_references(network_db) -> None:
    _cite(network_db, "hegel", "Plato", "Republic", 3)
    _cite(network_db, "kant", "Plato", "Republic", 2, source_method="rule_strong")
    _cite(network_db, "vulgate", "King James Bible", "Genesis")

    hegel, kant = ("Hegel", "Plato", 3), ("Kant", "Plato", 2)
    assert _pairs(network_summary(network_db, {}))[:2] == [hegel, kant]
    assert _pairs(network_summary(network_db, {"source_author": " Kant ,"})) == [kant]
    assert _pairs(network_summary(network_db, {"source_method": "rule_strong"})) == [kant]
    scripture = network_summary(network_db, {"corpus": "scrip"})
    assert _pairs(scripture) == [("Vulgate", "King James Bible", 1)]
    assert _pairs(scripture, "non_scrip") == []


def test_an_unknown_corpus_bucket_matches_nothing(network_db) -> None:
    _cite(network_db, "hegel", "Plato", "Republic")
    assert _pairs(network_summary(network_db, {"corpus": "no-such-bucket"})) == []


def test_each_author_keeps_only_their_five_heaviest_pairs(network_db) -> None:
    targets = ["Plato", "Aristotle", "Kant", "Hume", "Locke", "Spinoza"]
    for n, author in enumerate(targets, start=1):
        _cite(network_db, "hegel", author, "Work", n)
    _cite(network_db, "vulgate", "King James Bible", "Genesis", 9)

    top = _pairs(network_summary(network_db, {}), "per_author_top")
    assert [t for _, t, _ in top] == ["Spinoza", "Locke", "Hume", "Kant", "Aristotle"]


def test_heatmap_merges_book_names_and_reads_the_target_chunk(network_db) -> None:
    _cite(network_db, "hegel", "Vulgate", "Matthew", 2)
    _cite(network_db, "hegel", "Vulgate", "*", 1, target_chunk_id="vulgate")
    _cite(network_db, "hegel", "Vulgate", "Not a book", 4)

    cells = network_summary(network_db, {})["scripture_heatmap"]["cells"]
    assert cells == [{"author": "Hegel", "book": "Mt", "n": 3}]


def test_unlisted_methods_are_counted_as_other(network_db) -> None:
    _cite(network_db, "hegel", "Plato", "Republic", 2)
    _cite(network_db, "hegel", "Plato", "Phaedo", 1, source_method="embed_only")

    row = next(r for r in network_summary(network_db, {})["verification"] if r["author"] == "Hegel")
    assert (row["total"], row["parts"]["rule_weak"], row["other"]) == (3, 2, 1)
