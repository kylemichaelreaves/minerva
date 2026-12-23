"""#548 — `aggregate.refresh` rebuilds only what changed, and must agree with
a full `aggregate.build` row for row.

Every test ends in the same comparison: refresh, dump `lemma_counts`, rebuild
in full, dump again. A scoped rebuild that is fast and slightly wrong is worse
than the slow one, because nothing downstream would notice.
"""

from __future__ import annotations

import random
import sqlite3
from pathlib import Path

import pytest

from minerva import store
from minerva.concordance import aggregate, aggregate_refresh

_FILLER = "Filler"


class _Corpus:
    """Chunks and lemma rows written straight to the tables, with a clock of
    our own: `lemmatized_at` is part of the fingerprint and
    `CURRENT_TIMESTAMP` has one-second resolution."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn
        self.clock = 0
        self.n = 0
        # Bulk that never changes, so that touching one small work stays
        # under the share at which refresh prefers a full rebuild.
        self.add(_FILLER, "Bulk", "eng", ["pad"] * 400)

    def _work_id(self, author: str, work: str) -> int:
        self.conn.execute(
            "INSERT OR IGNORE INTO works (author, title, original_language, citation_system) "
            "VALUES (?, ?, 'grc', 'paragraph')",
            (author, work),
        )
        return self.conn.execute(
            "SELECT id FROM works WHERE author = ? AND title = ?", (author, work)
        ).fetchone()[0]

    def _edition_id(self, work_id: int) -> int:
        self.conn.execute(
            "INSERT INTO editions (work_id, name, language) SELECT ?, 'E', 'grc' "
            "WHERE NOT EXISTS (SELECT 1 FROM editions WHERE work_id = ?)",
            (work_id, work_id),
        )
        return self.conn.execute(
            "SELECT id FROM editions WHERE work_id = ?", (work_id,)
        ).fetchone()[0]

    def add(self, author: str, work: str, lang: str, lemmas: list) -> str:
        self.n += 1
        chunk_id = f"c{self.n}"
        work_id = self._work_id(author, work)
        self.conn.execute(
            "INSERT INTO chunks (chunk_id, work_id, edition_id, lang, source_file, text, ord) "
            "VALUES (?, ?, ?, ?, 's', 't', ?)",
            (chunk_id, work_id, self._edition_id(work_id), lang, self.n),
        )
        self.lemmatize(chunk_id, lemmas)
        return chunk_id

    def lemmatize(self, chunk_id: str, lemmas: list) -> None:
        """`lemmas` holds a lemma, or (lemma, lang) for a cross-script run."""
        self.clock += 1
        self.conn.execute("DELETE FROM chunk_lemmas WHERE chunk_id = ?", (chunk_id,))
        for i, item in enumerate(lemmas):
            lemma, lang = item if isinstance(item, tuple) else (item, None)
            self.conn.execute(
                "INSERT INTO chunk_lemmas (chunk_id, token_index, surface_form, "
                " surface_start, surface_end, lemma, lemma_fold, pos, lang) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'NOUN', ?)",
                (chunk_id, i, lemma, i, i + 1, lemma, lemma.lower(), lang),
            )
        self.conn.execute(
            "INSERT OR REPLACE INTO chunk_lemma_state VALUES (?, 'h', ?, ?)",
            (chunk_id, len(lemmas), f"2026-01-01 {self.clock:08d}"),
        )
        self.conn.commit()

    def drop(self, chunk_id: str) -> None:
        for table in ("chunk_lemmas", "chunk_lemma_state", "chunks"):
            self.conn.execute(f"DELETE FROM {table} WHERE chunk_id = ?", (chunk_id,))
        self.conn.commit()


@pytest.fixture
def corpus(tmp_path: Path):
    conn = store.open_db(tmp_path / "i.sqlite")
    yield _Corpus(conn)
    conn.close()


def _dump(conn: sqlite3.Connection) -> list[tuple]:
    return sorted(
        (tuple(r) for r in conn.execute("SELECT * FROM lemma_counts")),
        key=repr,
    )


def _refresh_matches_full(corpus: _Corpus, *, mode: str = "changed") -> dict:
    summary = aggregate_refresh.refresh(corpus.conn)
    scoped = _dump(corpus.conn)
    aggregate.build(corpus.conn)
    assert scoped == _dump(corpus.conn)
    assert summary["mode"] == mode
    return summary


def test_the_first_refresh_is_a_full_build(corpus):
    corpus.add("Plato", "Republic", "grc", ["a"])
    _refresh_matches_full(corpus, mode="full")


def test_an_unchanged_corpus_is_left_alone(corpus):
    corpus.add("Plato", "Republic", "grc", ["a"])
    aggregate.build(corpus.conn)
    before = corpus.conn.total_changes
    assert aggregate_refresh.refresh(corpus.conn)["mode"] == "current"
    assert corpus.conn.total_changes == before


def test_only_the_changed_work_is_rewritten(corpus):
    corpus.add("Plato", "Republic", "grc", ["a", "b"])
    c = corpus.add("Plato", "Meno", "grc", ["a", "c"])
    aggregate.build(corpus.conn)
    # A row the change cannot reach. If refresh rewrote everything, the
    # marker would be gone.
    corpus.conn.execute("UPDATE lemma_counts SET per_work_json = 'X' WHERE lemma = 'b'")
    corpus.conn.commit()

    corpus.lemmatize(c, ["a", "d", "d"])
    aggregate_refresh.refresh(corpus.conn)

    kept = corpus.conn.execute("SELECT per_work_json FROM lemma_counts WHERE lemma = 'b'")
    assert {r[0] for r in kept} == {"X"}
    corpus.lemmatize(c, ["a", "e"])
    aggregate.build(corpus.conn)
    corpus.lemmatize(c, ["a", "d", "d"])
    _refresh_matches_full(corpus)


def test_same_token_count_with_different_lemmas_is_noticed(corpus):
    c = corpus.add("Plato", "Meno", "grc", ["a", "b"])
    aggregate.build(corpus.conn)
    corpus.lemmatize(c, ["a", "z"])
    _refresh_matches_full(corpus)


def test_a_deleted_work_leaves_every_scope(corpus):
    """`index --incremental` deletes chunks without lemmatizing anything, so
    a refresh scoped to "chunks this pass processed" would keep them."""
    corpus.add("Plato", "Republic", "grc", ["a"])
    c = corpus.add("Zeno", "Lost", "grc", ["a", "gone"])
    aggregate.build(corpus.conn)
    corpus.drop(c)
    _refresh_matches_full(corpus)
    rows = corpus.conn.execute(
        "SELECT COUNT(*) FROM lemma_counts WHERE lemma = 'gone' OR scope_value IN ('Zeno', 'Lost')"
    )
    assert rows.fetchone()[0] == 0


def test_a_renamed_work_moves_its_counts(corpus):
    corpus.add("Plato", "Old", "grc", ["a"])
    aggregate.build(corpus.conn)
    corpus.conn.execute("UPDATE works SET title = 'New' WHERE title = 'Old'")
    corpus.conn.commit()
    _refresh_matches_full(corpus)


def test_a_title_shared_by_two_authors(corpus):
    """81 titles in the live index have several authors (`Genesis` has 7),
    and a work row is keyed on the title alone. Euripides's unchanged
    `Electra` has to be recounted without Sophocles's."""
    corpus.add("Sophocles", "Electra", "grc", ["a", "b"])
    corpus.add("Euripides", "Electra", "grc", ["a", "b", "b"])
    c = corpus.add("Euripides", "Ion", "grc", ["b"])
    corpus.add("Plato", "Ion", "grc", ["b", "b"])
    aggregate.build(corpus.conn)
    corpus.lemmatize(c, ["b", "x"])
    _refresh_matches_full(corpus)


def test_a_cross_script_run_changes_both_languages(corpus):
    corpus.add("Livy", "Ab urbe", "lat", ["plut"])
    c = corpus.add("Plato", "Meno", "grc", ["a", ("plut", "lat")])
    aggregate.build(corpus.conn)
    corpus.lemmatize(c, ["a", "b"])
    _refresh_matches_full(corpus)


def test_a_change_to_most_of_the_corpus_is_rebuilt_in_full(corpus):
    aggregate.build(corpus.conn)
    corpus.add("Hegel", "Logik", "deu", ["sein"] * 2000)
    _refresh_matches_full(corpus, mode="full")


def test_a_failed_refresh_keeps_the_old_table(corpus, monkeypatch):
    c = corpus.add("Plato", "Meno", "grc", ["a"])
    aggregate.build(corpus.conn)
    before = _dump(corpus.conn)
    corpus.lemmatize(c, ["b"])

    def boom(*_a):
        raise RuntimeError("boom")

    with monkeypatch.context() as m:
        m.setattr(aggregate_refresh, "_bulk_insert", boom)
        with pytest.raises(RuntimeError, match="boom"):
            aggregate_refresh.refresh(corpus.conn)
    assert _dump(corpus.conn) == before
    # Nor was the work marked as done.
    _refresh_matches_full(corpus)


@pytest.mark.parametrize("seed", range(6))
def test_random_edits_agree_with_a_full_build(corpus, seed):
    rng = random.Random(seed)
    authors, works = ["A", "B", "C"], [f"W{i}" for i in range(12)]

    def lemmas() -> list:
        return [
            (rng.choice("abcdefgh"), "lat") if rng.random() < 0.1 else rng.choice("abcdefgh")
            for _ in range(rng.randint(0, 5))
        ]

    live = [
        corpus.add(rng.choice(authors), rng.choice(works), rng.choice(["grc", "eng"]), lemmas())
        for _ in range(30)
    ]
    aggregate.build(corpus.conn)
    for _ in range(8):
        for _ in range(rng.randint(1, 3)):
            action = rng.random()
            if action < 0.4:
                corpus.lemmatize(rng.choice(live), lemmas())
            elif action < 0.7 and len(live) > 5:
                corpus.drop(live.pop(rng.randrange(len(live))))
            else:
                live.append(corpus.add(rng.choice(authors), rng.choice(works), "eng", lemmas()))
        _refresh_matches_full(corpus)
