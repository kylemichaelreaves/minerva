"""Rules that fire on Diogenes of Apollonia (DK 64) chunks: none, deliberately.

No fragment in this set names another author (#521, swept 2026-12-20). The
only names in these chunks come from Diels's critical apparatus, which the
`grc` chunks carry inline (`vgl. Plato Tim. 31`, `Hom. v 102ff.`). A
mention rule would cite the editor's notes, not the philosopher.

The empty tuple is still a decision, not an omission: it is the shape a
citation-free author takes (compare `aesop.py`, `theognis.py`), and it
keeps this author out of the "no rules module" count. Heraclitus and
Xenophanes, who do name their predecessors, have real modules.
"""

from __future__ import annotations

from . import Rule

RULES: tuple[Rule, ...] = ()
