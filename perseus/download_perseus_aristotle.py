#!/usr/bin/env python3
"""
Download Aristotle TEI/XML from the Perseus Digital Library using official dltext URLs.

Source: https://www.perseus.tufts.edu/hopper/

Coverage note — Perseus currently exposes these nine works as separate Greek/English
pairs (not the entire Bekker corpus: e.g. Categories / Analytics are not listed here).
See hopper search "Aristotle" for what Perseus adds over time.

Per-work licensing may differ; read the TEI <publicationStmt> before redistributing.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dl import dltext_main, download_one

# One XML file per work. Greek suffix is always odd starting at 0045; English next id.
ENGLISH_WORKS: list[tuple[str, str]] = [
    ("0046", "01_athenian_constitution_en"),
    ("0048", "02_economics_en"),
    ("0050", "03_eudemian_ethics_en"),
    ("0052", "04_metaphysics_en"),
    ("0054", "05_nicomachean_ethics_en"),
    ("0056", "06_poetics_en"),
    ("0058", "07_politics_en"),
    ("0060", "08_rhetoric_en"),
    ("0062", "09_virtues_and_vices_en"),
]

GREEK_WORKS: list[tuple[str, str]] = [
    ("0045", "01_athenian_constitution_gr"),
    ("0047", "02_economics_gr"),
    ("0049", "03_eudemian_ethics_gr"),
    ("0051", "04_metaphysics_gr"),
    ("0053", "05_nicomachean_ethics_gr"),
    ("0055", "06_poetics_gr"),
    ("0057", "07_politics_gr"),
    ("0059", "08_rhetoric_gr"),
    ("0061", "09_virtues_and_vices_gr"),
]


def main() -> int:
    return dltext_main(
        description=__doc__,
        bundles={"en": ("English", ENGLISH_WORKS), "gr": ("Greek", GREEK_WORKS)},
        default_lang="en",
        default_out=Path(__file__).resolve().parent / "raw_xml_aristotle",
        filename=lambda stem: f"perseus_aristotle_{stem}.xml",
        download_one_fn=download_one,
    )


if __name__ == "__main__":
    raise SystemExit(main())
