"""Tests for `minerva.reader.display`: native-script titles over English ones."""

from __future__ import annotations

import pytest

from minerva.reader.display import trilingual_display


@pytest.mark.parametrize(
    ("author", "work", "expected"),
    [
        ("Hebrew Bible", "Genesis", ("בראשית", "Bereshit · Genesis")),
        ("Quran", "Al-Baqarah", ("البقرة", "Al-Baqarah · The Cow")),
        ("Vulgate", "Matthew", ("Evangelium secundum Matthaeum", "Matthew")),
        ("Luther Bibel 1545", "Genesis", ("1. Mose", "Genesis")),
        ("Luther Bibel 1912", "Genesis", ("1. Mose", "Genesis")),
        # The Latin and English names are the same word: no subtitle.
        ("Vulgate", "Genesis", ("Genesis", None)),
    ],
)
def test_scripture_is_titled_in_its_own_language(author, work, expected):
    assert trilingual_display(author, work, "fallback") == expected


@pytest.mark.parametrize(
    "author", ["Hebrew Bible", "Quran", "Vulgate", "Luther Bibel 1912", "Plato"]
)
def test_a_work_with_no_native_title_keeps_the_fallback(author):
    assert trilingual_display(author, "No Such Book", "fallback") == ("fallback", None)
