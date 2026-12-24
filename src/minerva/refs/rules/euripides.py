"""Euripides has no refs rules, because the plays never name an author.

0 of his 1,515 chunks name Hesiod, Aeschylus, Anaxagoras or Protagoras, so
the ten rules that looked for them were removed (#1015). The only hits for
Homer are false: ὅμηρος is also the Greek for "hostage" (*Alcestis*,
*Bacchae*, *Orestes*, *Rhesus*). Allusion belongs to the embedding pass, not
to a name match."""

from __future__ import annotations

from . import Rule

RULES: tuple[Rule, ...] = ()
