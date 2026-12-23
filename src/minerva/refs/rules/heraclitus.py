"""Rules that fire on Heraclitus chunks (Diels–Kranz 22).

Heraclitus is the early case of a philosopher naming his predecessors in
order to attack them, and the fragments say so outright (#521):

* B 40: much learning does not teach sense, or it would have taught Hesiod
  and Pythagoras, Xenophanes and Hecataeus.
* B 42: Homer should be thrown out of the contests and flogged, and
  Archilochus too.
* B 56, B 105: Homer. B 57: Hesiod. B 129: Pythagoras.
* B 38 and B 39: Thales and Bias, named with approval.

**Script per language is the point of the forms below.** The ``grc``
chunks carry Diels's German critical apparatus inline, and it names
Homer, Hesiod, Pythagoras and Bias in Latin script (``Hesiod W.u.T.107``,
``Bias o. 73``) where no fragment does. So ``grc`` rules match Greek
script only, and the Latin-script German forms match only on ``deu``,
which is Diels's translation and carries no apparatus. The Greek forms
are the Ionic ones the fragments use (Πυθαγόρην, Ἑκαταῖον), which the
shared Attic tuples in ``_figures`` would miss; Homer and Hesiod, whose
forms the fragments share with Attic, use the shared tuples. ``Ἡσιόδωι``
is left out on purpose: its one occurrence is a Plutarch quotation inside
the apparatus.

Two ``grc`` rules fire 0 times today, and the cause is the OCR, not the
text. B 56 and B 105 name Homer as ``"Ounpwi``/``"Ounpov`` (#1014), and
B 42 has ``᾿Αρχίλοχον`` with a spacing breathing mark (#1013). Their
``deu`` twins fire, so every edge is still found, and the Greek rules
start matching once the text is repaired. Until then ``silent_rules`` in
manifest.yaml lists them (#1015).

Every rule is ``rule_weak``, so llm-verify judges the rows. There are
about two dozen, and ``rule_strong`` rows are never verified (#1011).
"""

from __future__ import annotations

from . import AuthorMentionRule, _figures

# (target, grc forms, deu forms)
_NAMED: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("Homer", _figures.HOMER_GRC, ("Homer",)),
    ("Hesiod", _figures.HESIOD_GRC, ("Hesiod",)),
    ("Pythagoras", ("Πυθαγόρης", "Πυθαγόρην"), ("Pythagoras",)),
    ("Xenophanes", ("Ξενοφάνης", "Ξενοφάνεα", "Ξενοφάνεά"), ("Xenophanes",)),
    ("Hecataeus", ("Ἑκαταῖος", "Ἑκαταῖον"), ("Hekataios",)),
    ("Archilochus", ("Ἀρχίλοχος", "Ἀρχίλοχον"), ("Archilochos",)),
    ("Thales", (), ("Thales",)),  # the Greek never names him (#1015)
    ("Bias", ("Βίας",), ("Bias",)),
)

RULES = tuple(
    AuthorMentionRule(
        name=f"heraclitus_{target.lower()}_{lang}",
        target_author=target,
        forms=forms,
        confidence=0.8,
        langs=(lang,),
    )
    for target, grc, deu in _NAMED
    for lang, forms in (("grc", grc), ("deu", deu))
    if forms
)
