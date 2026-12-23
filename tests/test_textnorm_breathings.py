"""Spacing breathing marks before Greek capitals (#1013).

The Diels scan and the First1KGreek files print the breathing of a capital
as its own character (``᾿Α``). NFC leaves that as two code points, so no
rule or search for ``Ἀ`` matches it. The examples are from the corpus.
"""

from __future__ import annotations

import pytest

from minerva.textnorm import compose_capital_breathings


@pytest.mark.parametrize(
    ("raw", "repaired"),
    [
        ("καὶ ᾿Αρχίλοχον ὁμοίως", "καὶ Ἀρχίλοχον ὁμοίως"),  # U+1FBF, Heraclitus B 42
        ("τὴν ῾Ρεβέκκαν", "τὴν Ῥεβέκκαν"),  # U+1FFE
        ("ὁ δὲ ᾽Α. παλαιὸν", "ὁ δὲ Ἀ. παλαιὸν"),  # U+1FBD
        ("\u02bcΑκούσατέ μου", "Ἀκούσατέ μου"),
        ("καθάπερ ᾿᾽Ε. φησι", "καθάπερ Ἐ. φησι"),  # the mark printed twice
        ("(᾿Εμπεδοκλῆς)", "(Ἐμπεδοκλῆς)"),
        ("\u02bcἈνάστηθι", "Ἀνάστηθι"),  # the letter already has its breathing
    ],
)
def test_breathing_joins_its_capital(raw: str, repaired: str) -> None:
    assert compose_capital_breathings(raw) == repaired
    assert compose_capital_breathings(repaired) == repaired


@pytest.mark.parametrize(
    "text",
    [
        "ἀλλ᾿ ἐγώ",  # elision
        "ἀλλ᾿Αἴας",  # elision with the space lost
        "μοι \u02bcστι",  # prodelision, before a small letter
        "᾿Κεραυνὸς",  # a misread letter: Κ takes no breathing
        "᾿Ροβοάμ",  # no composed Ρ with a smooth breathing exists
        "’Πλούτου δ' οὐδὲν",  # Theognis: a quotation mark
        "’Ἐν μὲν συσσίτοισιν",
        "plain text",
    ],
)
def test_other_marks_are_left_alone(text: str) -> None:
    assert compose_capital_breathings(text) == text


@pytest.mark.parametrize(
    ("raw", "repaired"),
    [
        ("καὶ ’Ιεβουσαῖον", "καὶ Ἰεβουσαῖον"),
        ("‘Ως δὲ κατέβαινεν", "Ὡς δὲ κατέβαινεν"),
        ("’Ἐξεγείρου", "Ἐξεγείρου"),
        ("ἀλλ’ ἐγώ", "ἀλλ’ ἐγώ"),
    ],
)
def test_quotes_count_as_breathings_only_on_request(raw: str, repaired: str) -> None:
    assert compose_capital_breathings(raw, quotes_are_breathings=True) == repaired
