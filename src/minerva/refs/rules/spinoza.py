"""Rules that fire on Spinoza chunks.

Spinoza's Latin engages Descartes as a near-constant interlocutor.
He uses "Cartesius" / "Renatus Cartesius" throughout the Ethica
and Tractatus Theologico-Politicus; the Principia philosophiae
Cartesianae more componentibus demonstrata is itself a geometric
reconstruction of Descartes's project.

Other targets (Maimonides, the Stoics) are mentioned less often and at
lower confidence by default. Hobbes is never named (#1015).
"""

from __future__ import annotations

from . import AuthorMentionRule, StrongMentionRule, _figures
from .scripture_cite import ScriptureCiteRuleSpinoza

RULES = (
    StrongMentionRule(
        name="spinoza_cartesius",
        target_author="Descartes",
        target_work="",
        forms=(
            "Cartesius",
            "Cartesii",
            "Cartesium",
            "Cartesio",
            "Renatus Cartesius",
            "Cartesianus",
            "Cartesianorum",
        ),
        confidence=0.93,
        langs=("lat",),
        note=(
            "Spinoza's primary interlocutor. The 'Cartesius' convention "
            "in Spinoza is as definitional as Aquinas's 'Philosophus' — "
            "every mention is Descartes, no ambiguity."
        ),
    ),
    AuthorMentionRule(
        name="spinoza_maimonides",
        target_author="Maimonides",
        target_work="",
        forms=("Maimonides", "Maimonidis", "Maimonidem"),
        confidence=0.75,
        langs=("lat",),
        note=("Maimonides is named in the TTP's chapters on prophecy and biblical hermeneutics."),
    ),
    AuthorMentionRule(
        name="spinoza_aristoteles",
        target_author="Aristotle",
        target_work="",
        forms=_figures.ARISTOTLE_LAT,
        confidence=0.6,
        langs=("lat",),
    ),
    AuthorMentionRule(
        name="spinoza_plato",
        target_author="Plato",
        target_work="",
        forms=("Plato", "Platonis", "Platonem", "Platone"),
        confidence=0.55,
        langs=("lat",),
    ),
    AuthorMentionRule(
        name="spinoza_seneca",
        target_author="Seneca",  # out-of-corpus
        target_work="",
        forms=("Seneca", "Senecae", "Senecam"),
        confidence=0.55,
        langs=("lat",),
    ),
    # ── Latin Vulgate cites. The *Tractatus Theologico-Politicus* is a
    # book of biblical criticism, and until #576 the corpus recorded none
    # of its scripture citations. #576 registered the two generic Latin
    # rules: 25 candidates, 21 of them chapter-only, and the Roman rule's
    # four all misread Spinoza's `v.` (versus) as chapter 5. His own
    # convention, "Gen. cap. 20 v. 6", needs its own rule (#809), which
    # also covers the shapes the generic rules caught.
    #
    # He numbers verses as the Hebrew does (#1067), except in "Deut. cap. 13.
    # v. 8. 9.": "nor conceal him, but kill him" is Hebrew 13:9-10.
    ScriptureCiteRuleSpinoza(
        name="spinoza_scripture_cite_lat",
        hebrew_verses=True,
        target_numbered=frozenset({"Deut 13:8"}),
    ),
)
