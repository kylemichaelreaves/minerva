"""``find_nfc_spans``: search composed text, answer in stored offsets (#1102)."""

from __future__ import annotations

import pytest

from minerva.text import find_nfc_spans


@pytest.mark.parametrize(
    ("text", "form", "found"),
    [
        ("Geist, Geist", "Geist", ["Geist", "Geist"]),
        ("a\u0308 Geist", "Geist", ["Geist"]),
        ("a\u0308 u\u0308ber", "\u00fcber", ["u\u0308ber"]),
        # The form may be typed decomposed, too.
        ("\u00fcber", "u\u0308ber", ["\u00fcber"]),
        # A phrase, with a decomposed letter in each word.
        ("o\u0308 scho\u0308ne Mu\u0308he", "sch\u00f6ne M\u00fche", ["scho\u0308ne Mu\u0308he"]),
        # A mark that composes with nothing stays with its letter.
        ("a\u0308 q\u0302", "q", ["q\u0302"]),
        ("a\u0308", "", []),
        ("a\u0308", "Geist", []),
    ],
)
def test_each_span_reads_the_match_in_the_stored_text(text, form, found) -> None:
    assert [text[start:end] for start, end in find_nfc_spans(text, form)] == found
