#!/usr/bin/env python3
"""
Download Homer's Iliad + Odyssey TEI/XML from the Perseus Digital Library.

Source: https://www.perseus.tufts.edu/hopper/ (Perseus:text:1999.01.NNNN)

Coverage:
  * Iliad   — Greek (Allen ed., Oxford 1920) + English (Murray, Loeb 1924)
  * Odyssey — Greek (Allen ed., Oxford 1919) + English (Murray, Loeb 1919)

Structure on the wire: each work is a single TEI.2 file with 24 books
(`<div1 type="Book" n="N">`) split into Perseus "cards"
(`<milestone unit="card" n="<starting-line>" />`). The minerva TEI
parser (src/minerva/tei.py) treats each card as a chunk boundary and
emits `section="<book>.<starting-line>"` locators, so a Homer
citation reads like Il. 1.33 or Od. 12.108 — the standard scholarly
form.

Per-work licensing may differ; read the TEI <publicationStmt> before
redistributing.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dl import dltext_main, download_one

# Perseus's id scheme pairs the same work in two adjacent numeric
# slots — odd = Greek source, even = English translation. Confirmed
# by probing the TEI <titleStmt> on each: 0133/0135 = Greek, 0134/0136
# = English.
GREEK_WORKS: list[tuple[str, str]] = [
    ("0133", "01_iliad_gr"),
    ("0135", "02_odyssey_gr"),
]

ENGLISH_WORKS: list[tuple[str, str]] = [
    ("0134", "01_iliad_en"),
    ("0136", "02_odyssey_en"),
]


def main() -> int:
    return dltext_main(
        description=__doc__,
        bundles={"en": ("English", ENGLISH_WORKS), "gr": ("Greek", GREEK_WORKS)},
        default_lang="both",
        default_out=Path(__file__).resolve().parent / "raw_xml_homer",
        filename=lambda stem: f"perseus_homer_{stem}.xml",
        download_one_fn=download_one,
    )


if __name__ == "__main__":
    raise SystemExit(main())
