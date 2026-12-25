"""Whitespace-normalised text windows around a span match, plus the
shared occurrence-finder used by every "find a surface form in chunk
text" path (issue #71)."""

from __future__ import annotations

import unicodedata

# Closing punctuation that should hug the preceding word (no leading space).
ATTACHED_TRAIL = ",.;:!?)]}»"
# Opening punctuation that should hug the following word.
ATTACHED_LEAD = "([{«"


def find_occurrences(text: str, form: str, *, allow_overlap: bool = False) -> list[int]:
    """Return the start offsets of every occurrence of ``form`` in ``text``.

    ``allow_overlap`` controls the advance after a hit — this is the one
    place that decision is made, so callers can't silently diverge:

    * ``False`` (default) advances past the whole match, so a
      self-overlapping form (e.g. ``"aa"`` in ``"aaa"``) yields distinct,
      non-overlapping occurrences. Used by the glossary importer's
      auto-tagging, where each occurrence should be counted once.
    * ``True`` advances by one char, so overlapping matches are all
      reported. Used by the manual ``terms tag`` CLI so a curator can
      address any textual position of the form.
    """

    if not form:
        return []
    out: list[int] = []
    start = 0
    step = len(form) if not allow_overlap else 1
    while True:
        idx = text.find(form, start)
        if idx == -1:
            break
        out.append(idx)
        start = idx + step
    return out


def _composed_with_spans(text: str) -> tuple[str, list[tuple[int, int]]]:
    """``text`` in NFC, and for each composed character the span of ``text``
    it came from: a letter together with its combining marks."""

    starts = [i for i, ch in enumerate(text) if i == 0 or not unicodedata.combining(ch)]
    composed: list[str] = []
    spans: list[tuple[int, int]] = []
    for start, end in zip(starts, [*starts[1:], len(text)], strict=True):
        letter = unicodedata.normalize("NFC", text[start:end])
        composed.append(letter)
        spans.extend([(start, end)] * len(letter))
    return "".join(composed), spans


def find_nfc_spans(text: str, form: str) -> list[tuple[int, int]]:
    """``(start, end)`` in ``text`` of every non-overlapping occurrence of
    ``form``, whether either writes an accent composed or as a combining mark.

    The spans index ``text`` as given, so ``text[start:end]`` reads the match
    as stored. A match always takes in all of a letter's combining marks.
    """

    form = unicodedata.normalize("NFC", form)
    if unicodedata.is_normalized("NFC", text):
        return [(i, i + len(form)) for i in find_occurrences(text, form)]
    composed, spans = _composed_with_spans(text)
    return [(spans[i][0], spans[i + len(form) - 1][1]) for i in find_occurrences(composed, form)]


def plain_window(
    text: str, start: int, end: int, *, radius: int = 40, ellipsis: bool = False
) -> str:
    """Whitespace-collapsed text window around ``[start, end)``.

    A single readable line (all whitespace runs collapse to one space)
    for curator-facing context snippets. When ``ellipsis`` is set, prefix
    / suffix ``…`` mark truncation at the text boundaries.
    """

    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    window = " ".join(text[lo:hi].split())
    if ellipsis:
        if lo > 0:
            window = "…" + window
        if hi < len(text):
            window = window + "…"
    return window


def _window_bounds(text: str, start: int, end: int, radius: int) -> tuple[int, int, str, str, str]:
    lo = max(0, start - radius)
    hi = min(len(text), end + radius)
    before = " ".join(text[lo:start].split())
    match = text[start:end]
    after = " ".join(text[end:hi].split())
    return lo, hi, before, match, after


def build_mark_snippet(
    text: str, start: int, end: int, *, radius: int = 40
) -> dict[str, int | str]:
    """Return a single snippet string plus ``match_start`` / ``match_end``."""

    if start < 0 or end < start or end > len(text):
        return {"snippet": text, "match_start": 0, "match_end": len(text)}

    _lo, _hi, before, match, after = _window_bounds(text, start, end, radius)
    if before:
        sep = "" if before[-1] in ATTACHED_LEAD else " "
        prefix = f"{before}{sep}"
    else:
        prefix = ""
    if after:
        sep = "" if after[0] in ATTACHED_TRAIL else " "
        suffix = f"{sep}{after}"
    else:
        suffix = ""
    snippet = f"{prefix}{match}{suffix}"
    return {
        "snippet": snippet,
        "match_start": len(prefix),
        "match_end": len(prefix) + len(match),
    }


def build_kwic(text: str, start: int, end: int, radius: int) -> dict[str, str]:
    """Return left / match / right KWIC columns with truncation ellipses."""

    if start < 0 or end < start or end > len(text):
        return {"kwic_left": "", "kwic_match": text, "kwic_right": ""}

    lo, hi, left, match, right = _window_bounds(text, start, end, radius)
    left_sep = " " if left and left[-1] not in ATTACHED_LEAD else ""
    right_sep = " " if right and right[0] not in ATTACHED_TRAIL else ""
    leading_ellipsis = "… " if lo > 0 else ""
    trailing_ellipsis = " …" if hi < len(text) else ""
    return {
        "kwic_left": f"{leading_ellipsis}{left}{left_sep}".rstrip(),
        "kwic_match": match,
        "kwic_right": f"{right_sep}{right}{trailing_ellipsis}".lstrip(),
    }
