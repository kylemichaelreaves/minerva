"""Rules that fire on Descartes chunks.

Descartes is famously citation-averse — he presents the Meditations
as starting from nothing but the natural light. The audit counts
(2026-07, LIKE-matches over 3,312 chunks) bear that out, but the few
names he does use are load-bearing:

* **Aristotle (8)** — "Aristote" and the school ("péripatéticiens",
  "l'École") stand for the scholastic physics the Principes replace.
* **Plato (9)** — usually paired with Aristotle as the two ancient
  authorities.
* **Augustine (6)** — the cogito parallel Arnauld presses in the
  Fourth Objections; Descartes concedes it in the Replies.
* **Aquinas ("saint Thomas", 6)** — the Third Meditation's causal
  proof and the O&R discussions of God's existence engage him
  directly.
* **Socrates (3)** — routed to Plato (the corpus host).
* **Archimedes (5)** — the fixed-point simile opening Meditation II;
  out-of-corpus target.
* **Scripture** — sparse but real: the Replies quote Exodus's "ego
  sum qui sum" / Genesis; both French and Latin cite shapes occur
  (the corpus holds Latin originals AND French translations,
  including the Objections & Réponses).

The Objections chunks (block_type='objection', by Caterus / Hobbes /
Arnauld / Gassendi et al.) dispatch through this module too — their
source author is the Descartes corpus even though the voice is the
objector's. That's fine: an objection citing "saint Augustin" is
still a real cross-reference anchored at that chunk, and the reader's
citation label already attributes the voice correctly.

**Hobbes is the one objector Descartes answers without naming (#522).**
The name occurs 0 times in 3,312 chunks, so no mention rule can find the
exchange. The Third Objections are printed objection and reply
alternating, so there is no ``Rép. III`` section. Descartes's replies are
the chunks inside ``Obj. III`` that carry no ``speaker`` (31 of 82;
Hobbes's own 51 carry ``speaker='Hobbes'``). :class:`RepliesToObjectorRule`
keys on exactly that, structurally. The ``speaker='Hobbes'`` chunks get no
edge: they are Hobbes's words, and a ``disputes`` row on them would claim
that Descartes wrote them. ``Obj. VI``'s five untagged chunks look the same
but relay questions from unnamed "personnes de très bon esprit", so the
rule is not widened to them.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from . import AuthorMentionRule, Candidate, ChunkInfo, StrongMentionRule
from .scripture_cite import ScriptureCiteRule, ScriptureCiteRuleFr


@dataclass(frozen=True)
class RepliesToObjectorRule:
    """Emits one ``disputes`` row per unvoiced chunk of an objection block.

    Fires when the chunk's section label opens with ``block`` (compared up
    to the first comma, so ``Obj. II`` never matches ``Obj. III``) and the
    chunk has no ``speaker``. The target is structural, not inferred from
    the text, hence ``rule_strong``.
    """

    name: str
    block: str
    objector: str
    confidence: float = 0.95

    def scan(self, chunk: ChunkInfo) -> Iterable[Candidate]:
        if chunk.speaker is not None or not chunk.section:
            return
        if chunk.section.split(",", 1)[0].strip() != self.block:
            return
        yield Candidate(
            source_chunk_id=chunk.chunk_id,
            source_span_start=None,
            source_span_end=None,
            source_form_snapshot=chunk.section,
            target_author=self.objector,
            target_work="",
            target_locator=None,
            reference_type="disputes",
            confidence=self.confidence,
            source_method="rule_strong",
            note=(
                f"Structural: an unvoiced chunk of {self.block} is Descartes's "
                f"reply to {self.objector}'s objection."
            ),
        )


RULES = (
    # ── Structural: Descartes's replies to Hobbes, inside Obj. III (#522).
    RepliesToObjectorRule(name="descartes_replies_hobbes", block="Obj. III", objector="Hobbes"),
    # ── Scripture: Latin cites in the originals, French in the
    # translations / Objections & Réponses.
    ScriptureCiteRule(name="descartes_scripture_cite_lat"),
    ScriptureCiteRuleFr(name="descartes_scripture_cite_fr"),
    # Aristotle — named directly and via the school. In Descartes's
    # polemical context "péripatéticiens" / "l'École" is a reference
    # to Aristotelian physics, not a loose adjective.
    AuthorMentionRule(
        name="descartes_aristote",
        target_author="Aristotle",
        target_work="",
        forms=(
            "Aristote",
            "Aristoteles",
            "Aristotelem",
            "péripatéticien",
            "péripatéticiens",
            "aristotélicien",
        ),
        confidence=0.8,
        langs=("fra", "lat"),
    ),
    AuthorMentionRule(
        name="descartes_platon",
        target_author="Plato",
        target_work="",
        forms=("Platon", "Plato", "Platonem", "platonicien", "platoniciens"),
        confidence=0.75,
        langs=("fra", "lat"),
    ),
    # Socrates → Plato (corpus host for the Socratic corpus).
    AuthorMentionRule(
        name="descartes_socrate",
        target_author="Plato",
        target_work="",
        forms=("Socrate", "Socratem", "Socrates"),
        confidence=0.6,
        langs=("fra", "lat"),
    ),
    # Augustine — the famous cogito precedent (Civ. Dei XI.26)
    # Arnauld raises in the Fourth Objections. Strong: "saint
    # Augustin" in this corpus is never anyone else.
    StrongMentionRule(
        name="descartes_augustin",
        target_author="Augustine",
        target_work="",
        forms=("saint Augustin", "S. Augustin", "Augustin", "Augustinus", "Augustini"),
        confidence=0.88,
        langs=("fra", "lat"),
        note="Arnauld's Fourth Objections press the Augustine cogito "
        "parallel; Descartes's Replies engage it directly.",
    ),
    # Aquinas — engaged by name in the Third Meditation discussions
    # and the Objections & Réponses on the proofs of God.
    StrongMentionRule(
        name="descartes_saint_thomas",
        target_author="Aquinas",
        target_work="",
        forms=("saint Thomas", "S. Thomas", "sanctus Thomas", "divus Thomas"),
        confidence=0.85,
        langs=("fra", "lat"),
    ),
    # Archimedes — the Meditation II fixed-point simile. Out-of-corpus
    # target; lands in reference_targets.
    AuthorMentionRule(
        name="descartes_archimede",
        target_author="Archimedes",
        target_work="",
        forms=("Archimède", "Archimedes", "Archimede"),
        confidence=0.8,
        langs=("fra", "lat"),
    ),
    # Epicurus — named in the Objections & Réponses discussions of
    # atomism and the senses.
    AuthorMentionRule(
        name="descartes_epicure",
        target_author="Epicurus",
        target_work="",
        forms=("Épicure", "Epicure", "Epicurus", "épicurien", "épicuriens"),
        confidence=0.7,
        langs=("fra", "lat"),
    ),
)
