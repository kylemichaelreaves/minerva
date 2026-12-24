"""Sophocles has no refs rules, because the plays never name an author.

0 of his 583 chunks name Homer or Hesiod, in Greek or English, under any
spelling, so the four rules that looked for them were removed (#1015).
Allusion belongs to the embedding pass, not to a name match."""

from __future__ import annotations

from . import Rule

RULES: tuple[Rule, ...] = ()
