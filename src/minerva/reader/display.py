"""Display-title helpers for RTL and trilingual works.

Each scripture corpus stores its books under the canonical English
title in ``chunks_full.work`` (so retrieval and cross-references
work uniformly across translations) but renders a native-language
title in the Reader sidebar + heading via ``display_title``. The
optional ``display_subtitle`` carries a transliteration plus the
English equivalent so readers who don't know the source script
can still browse.

Coverage today:

* **Hebrew Bible** — Hebrew script + transliteration + English.
* **Quran** — Arabic script + transliteration + English.
* **Vulgate** — Latin title + English subtitle.
* **Luther Bibel 1545 / 1912** — German title + English subtitle.
"""

from __future__ import annotations

from collections.abc import Callable

from ..authors.hebrew_mt_works import find_book_by_english as _find_mt_book
from ..authors.luther_book_names import german_name as _luther_german
from ..authors.quran_works import find_surah_by_transliteration as _find_surah
from ..authors.vulgate_book_names import latin_name as _vulgate_latin


def _hebrew_display(work: str) -> tuple[str, str | None] | None:
    book = _find_mt_book(work)
    if book is None:
        return None
    return book.hebrew_script, f"{book.hebrew_transliterated} · {book.english}"


def _quran_display(work: str) -> tuple[str, str | None] | None:
    surah = _find_surah(work)
    if surah is None:
        return None
    return surah.arabic, f"{surah.transliteration} · {surah.english}"


def _vulgate_display(work: str) -> tuple[str, str | None] | None:
    return _native_over_english(_vulgate_latin(work), work)


def _luther_display(work: str) -> tuple[str, str | None] | None:
    return _native_over_english(_luther_german(work), work)


def _native_over_english(native: str | None, work: str) -> tuple[str, str | None] | None:
    if native is None:
        return None
    # Suppress the subtitle when the Latin and English names
    # coincide (Genesis, Exodus, Amos, Daniel, …) — otherwise
    # the Reader heading renders the same word twice.
    return native, work if native != work else None


# Each returns None for a work it has no native title for.
_DISPLAY_BY_AUTHOR: dict[str, Callable[[str], tuple[str, str | None] | None]] = {
    "Hebrew Bible": _hebrew_display,
    "Quran": _quran_display,
    "Vulgate": _vulgate_display,
    "Luther Bibel 1545": _luther_display,
    "Luther Bibel 1912": _luther_display,
}


def trilingual_display(
    author: str, work: str, fallback_title: str
) -> tuple[str, str | None]:
    """Return ``(display_title, display_subtitle)`` for a (author, work)."""

    display = _DISPLAY_BY_AUTHOR.get(author)
    titles = display(work) if display is not None else None
    return titles if titles is not None else (fallback_title, None)
