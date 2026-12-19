#!/usr/bin/env python3
"""
Download Plato TEI/XML from the Perseus Digital Library using official dltext URLs.

Source: https://www.perseus.tufts.edu/hopper/

Per-segment licensing varies; many contributed texts use Creative Commons. Before
redistributing or publishing a derived corpus, open each XML file and read the
<publicationStmt> / license metadata inside the TEI header, and comply with it.

English Plato volumes on Perseus are grouped like the linked Loeb editions;
each XML bundle contains multiple dialogues.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dl import dltext_main, download_one

# (suffix after "1999.01.", output stem)
ENGLISH_VOLUMES: list[tuple[str, str]] = [
    ("0170", "01_euthyphro_apology_crito_phaedo_en"),
    ("0172", "02_cratylus_theaetetus_sophist_statesman_en"),
    ("0174", "03_parmenides_philebus_symposium_phaedrus_en"),
    ("0176", "04_alcibiades_hipparchus_charmides_laches_lysis_en"),
    ("0178", "05_euthydemus_protagoras_gorgias_meno_en"),
    ("0180", "06_hippias_ion_menexenus_timaeus_critias_en"),
    ("0164", "07_letters_en"),
    ("0166", "08_laws_en"),
    ("0168", "09_republic_en"),
]

GREEK_VOLUMES: list[tuple[str, str]] = [
    ("0169", "01_euthyphro_apology_crito_phaedo_gr"),
    ("0171", "02_cratylus_theaetetus_sophist_statesman_gr"),
    ("0173", "03_parmenides_philebus_symposium_phaedrus_gr"),
    ("0175", "04_alcibiades_hipparchus_charmides_laches_lysis_gr"),
    ("0177", "05_euthydemus_protagoras_gorgias_meno_gr"),
    ("0179", "06_hippias_ion_menexenus_timaeus_critias_gr"),
    ("0163", "07_epistles_gr"),
    ("0165", "08_laws_gr"),
    ("0167", "09_republic_gr"),
]


def main() -> int:
    return dltext_main(
        description=__doc__,
        bundles={"en": ("English", ENGLISH_VOLUMES), "gr": ("Greek", GREEK_VOLUMES)},
        default_lang="en",
        default_out=Path(__file__).resolve().parent / "raw_xml",
        filename=lambda stem: f"perseus_{stem}.xml",
        download_one_fn=download_one,
        user_agent=(
            "platonic-corpus-fetch/1.0 (+personal research; respects Perseus terms; "
            "contact: local user)"
        ),
        unit="volumes",
    )


if __name__ == "__main__":
    raise SystemExit(main())
