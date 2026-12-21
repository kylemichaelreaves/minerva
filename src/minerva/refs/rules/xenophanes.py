"""Rules that fire on Xenophanes chunks (Diels–Kranz 21).

Xenophanes's theology is an attack on named poets (#521). B 11: Homer and
Hesiod attributed to the gods all that is shameful among men. Homer and
Hesiod come up again in B 10, B 12 and B 13, and B 19 reports him on
Thales.

As in ``heraclitus.py``, the ``grc`` chunks carry Diels's German apparatus
inline (``Er wehrt die Rezitation von Hesiods Theog. ab``), so ``grc``
rules match Greek script only and the German forms match only on ``deu``.
Mentions of Xenophanes himself are dropped by ``AuthorMentionRule``'s
self-reference check. ``xenophanes_thales_grc`` fires 0 times: the Thales
of B 19 is a German report with no Greek name in the chunk. It is kept
so that the ``grc``/``deu`` pair stays symmetric (#1015).
"""

from __future__ import annotations

from . import AuthorMentionRule, _figures

# (target, grc forms, deu forms)
_NAMED: tuple[tuple[str, tuple[str, ...], tuple[str, ...]], ...] = (
    ("Homer", _figures.HOMER_GRC, ("Homer",)),
    ("Hesiod", _figures.HESIOD_GRC, ("Hesiod",)),
    ("Thales", ("Θαλῆς",), ("Thales",)),
)

RULES = tuple(
    AuthorMentionRule(
        name=f"xenophanes_{target.lower()}_{lang}",
        target_author=target,
        forms=forms,
        confidence=0.8,
        langs=(lang,),
    )
    for target, grc, deu in _NAMED
    for lang, forms in (("grc", grc), ("deu", deu))
)
