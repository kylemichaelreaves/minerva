"""Parser for the Lemaistre de Sacy (1696) French Catholic Bible.

Per-edition adapter over :mod:`minerva.osis_bible`. The gratis-bible
``fr/sacc.xml`` distribution is technically the 1759 "Bible de Saci"
— an 18th-c. revised edition of Sacy's original 1696 Port-Royal
translation.

The file is not a copy of the Vulgate's numbering (#1027). It lacks the
deuterocanon (137 chapters), and its Psalms are divided into more, shorter
verses than the Vulgate's (Ps 26 has 20, not 14), though the Psalm
*chapters* agree. Its verse ids also had errors of their own, such as two
chapters of Ezekiel run together. ``scripts/clean-sacy-fra.py`` repairs
those, and must be run on a fresh download before ``minerva ingest``.

Source: gratis-bible's ``fr/sacc.xml``.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from minerva.sources import osis_bible
from minerva.tei import Chunk


def parse_dir(directory: Path) -> Iterator[Chunk]:
    """Yield Chunks for every Sacy verse under ``directory``."""

    yield from osis_bible.parse_dir(
        directory,
        corpus="sacy",
        author="Sacy",
        lang="fra",
        edition_year="1696",
        translator="Louis-Isaac Lemaistre de Sacy",
    )
