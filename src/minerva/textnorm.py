"""Shared OCR text-normalization primitives.

Single source of truth for the typographic-glyph normalization that
several ``scripts/clean-*.py`` OCR-cleanup passes (Rousseau,
Boulainvilliers, and the Gobineau / Renan / Hobbes shims that import
the Boulainvilliers pipeline) each used to redefine by hand. Keeping
one copy here removes the drift risk a prior audit flagged.

Scope is deliberately narrow: only the *verbatim-identical* core is
hoisted. Author- or language-specific operations (dictionary-guided
``f``→``s`` long-s repair, running-header strips, glyph-soup line
predicates) stay in their call sites because they legitimately differ
between sources — e.g. the long-s ``f``→``s`` pass false-positives on
German ``-schaft`` / ``-kraft`` and English ``different`` /
``sufficient``, so 19th-c authors skip it entirely.

Stdlib-only; importable as ``from minerva import textnorm`` or
``from minerva.textnorm import replace_long_s``.
"""

from __future__ import annotations

import re
import unicodedata

# Typographic-ligature → ASCII decompositions. Covers the medial
# long-s (U+017F) plus the Unicode "Alphabetic Presentation Forms"
# ligatures (U+FB00–FB06) that EPUB / Google-Books OCR ships as atomic
# codepoints. Modern orthography expects them decomposed.
#
# This is the literal map both clean-rousseau-long-s.py and
# clean-boulainvilliers-texts.py defined independently (identical keys
# and values); it is the genuine common core.
LIGATURE_MAP: dict[str, str] = {
    # Long-s (medial s): U+017F. Not strictly a ligature but in the
    # same early-typography family — normalized in the same pass.
    "ſ": "s",  # ſ
    "ﬀ": "ff",  # ﬀ
    "ﬁ": "fi",  # ﬁ
    "ﬂ": "fl",  # ﬂ
    "ﬃ": "ffi",  # ﬃ
    "ﬄ": "ffl",  # ﬄ
    "ﬅ": "st",  # ﬅ
    "ﬆ": "st",  # ﬆ
}

# Just the long-s codepoint → plain ``s``. The narrowest shared op,
# exposed separately for call sites (e.g. Rousseau) that only care
# about long-s rather than the full ligature family.
LONG_S_MAP: dict[str, str] = {"ſ": "s"}


def replace_long_s(text: str) -> str:
    """Replace the medial long-s glyph (U+017F ``ſ``) with plain ``s``.

    Does not touch the other ligatures or run NFC normalization — use
    :func:`normalize_ligatures` for the full early-typography pass.
    """

    return text.replace("ſ", "s")


def normalize_ligatures(text: str) -> str:
    """Decompose long-s + U+FB00–FB06 ligatures, then NFC-normalize.

    Applies every :data:`LIGATURE_MAP` substitution and then NFC
    normalizes so any split combining marks (e.g. ``e`` + U+0301 → ``é``)
    re-compose. Idempotent.
    """

    for src, dst in LIGATURE_MAP.items():
        text = text.replace(src, dst)
    return unicodedata.normalize("NFC", text)


# Spacing characters that sources print as the breathing of a capital, mapped
# to the combining mark: smooth (koronis, psili, modifier apostrophe) and
# rough (dasia).
_BREATHINGS: dict[str, str] = {
    "\u1fbd": "\u0313",
    "\u1fbf": "\u0313",
    "\u02bc": "\u0313",
    "\u1ffe": "\u0314",
}
_QUOTE_BREATHINGS: dict[str, str] = {**_BREATHINGS, "\u2019": "\u0313", "\u2018": "\u0314"}


def _capital_breathing_re(marks: dict[str, str]) -> re.Pattern[str]:
    # Not after a letter: there the mark is an elision (``ἀλλ᾿Αἴας``).
    return re.compile(rf"(?<!\w)([{''.join(marks)}]+)([\u0370-\u03ff\u1f00-\u1fff])")


_BREATHING_RE = _capital_breathing_re(_BREATHINGS)
_QUOTE_BREATHING_RE = _capital_breathing_re(_QUOTE_BREATHINGS)


def compose_capital_breathings(text: str, *, quotes_are_breathings: bool = False) -> str:
    """Join a spacing breathing mark to the Greek capital after it (#1013).

    ``᾿Αρχίλοχον`` becomes ``Ἀρχίλοχον``. NFC does not do this, because the
    mark is a character of its own. Where the capital already has a breathing,
    the extra mark is dropped. Where no such letter exists (``᾿Κ``, an OCR
    misreading), nothing changes.

    ``quotes_are_breathings`` also reads ``’`` and ``‘`` that way. Only for a
    source that prints no quotation marks: in Theognis they open speeches.
    Idempotent.
    """

    marks = _QUOTE_BREATHINGS if quotes_are_breathings else _BREATHINGS
    pattern = _QUOTE_BREATHING_RE if quotes_are_breathings else _BREATHING_RE

    def join(match: re.Match[str]) -> str:
        letter = match[2]
        if not letter.isupper():
            return match[0]
        if not {"\u0313", "\u0314"}.isdisjoint(unicodedata.normalize("NFD", letter)):
            return letter
        composed = unicodedata.normalize("NFC", letter + marks[match[1][0]])
        return composed if len(composed) == 1 else match[0]

    return pattern.sub(join, text)
