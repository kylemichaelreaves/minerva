"""Rules that never match anything: which are gone, and which are kept (#1015)."""

from __future__ import annotations

from pathlib import Path

import pytest

from minerva.refs import rules as refs_rules
from minerva.refs.rules.loader import load_author_rules_from_yaml
from minerva.refs.rules.scripture_cite import default_scripture_rules


def _names(rules: object) -> list[str]:
    return [r.name for r in rules]  # type: ignore[attr-defined]


def test_aquinas_boethius_reads_the_spelling_the_corpus_uses() -> None:
    chunk = refs_rules.ChunkInfo(
        chunk_id="c",
        author="Aquinas",
        work="Sentencia libri De anima",
        lang="lat",
        section=None,
        text="ut Boetius refert in musica; et Boetii et Boetium et Boetio. Boethius dicit.",
        speaker=None,
    )
    found = [
        c.source_form_snapshot
        for c in refs_rules.apply_rules_to_chunk(chunk)
        if c.target_author == "Boethius"
    ]
    assert found == ["Boetius", "Boetii", "Boetium", "Boetio", "Boethius"]


def test_scripture_rules_are_registered_for_the_named_languages_only() -> None:
    assert _names(default_scripture_rules("x", langs=("fra",))) == [
        "x_scripture_cite_fr",
        "x_scripture_cite_fr_roman",
    ]
    assert len(default_scripture_rules("x")) == 6


def test_an_unknown_scripture_language_is_refused() -> None:
    # A typo would otherwise register nothing and look like a clean author.
    with pytest.raises(ValueError, match="ger"):
        default_scripture_rules("x", langs=("ger",))


def test_a_yaml_spec_names_its_scripture_languages(tmp_path: Path) -> None:
    spec = tmp_path / "x.yaml"
    spec.write_text("author: X\nscripture_langs: [deu]\n", encoding="utf-8")
    assert _names(load_author_rules_from_yaml(spec, prefix="x")) == [
        "x_scripture_cite_de",
        "x_scripture_cite_de_roman",
    ]
    spec.write_text("author: X\n", encoding="utf-8")
    assert len(load_author_rules_from_yaml(spec, prefix="x")) == 6


@pytest.mark.parametrize("author", ["Aeschylus", "Euripides", "Sophocles"])
def test_the_tragedians_have_a_module_and_no_rules(author: str) -> None:
    assert refs_rules._rules_for_author(author) == ()


@pytest.mark.parametrize("lang", ["eng", "lat"])
def test_a_rule_without_langs_fires_in_every_language(lang: str) -> None:
    rule = refs_rules.AuthorMentionRule(name="t", target_author="Plato", forms=("Plato",))
    chunk = refs_rules.ChunkInfo("c", "Hobbes", "W", lang, None, "Plato dixit", None)
    assert [c.target_author for c in rule.scan(chunk)] == ["Plato"]
