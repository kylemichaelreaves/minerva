"""Line shapes of the Vulgate and SBLGNT sources, whose real files are not
in the repository."""

from __future__ import annotations

from pathlib import Path

import pytest

from minerva.sources import sblgnt, vulgate


def test_vulgate_verse_lines_are_cleaned_and_other_lines_skipped(tmp_path: Path) -> None:
    source = tmp_path / "Ps.lat"
    source.write_text(
        "an editorial line\n"
        "1:1 [Beatus vir / qui non abiit]  \\\n"
        "1:2   sed in lege Domini\n"
        "1:3   \n",
        encoding="utf-8",
    )

    chunks = list(
        vulgate.parse_file(source, book_title="Psalmi", book_abbr="Ps", work_code="vulg-ps")
    )

    assert [(c.section, c.text) for c in chunks] == [
        ("Ps 1:1", "Beatus vir qui non abiit"),
        ("Ps 1:2", "sed in lege Domini"),
    ]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Matthew 1:1", ("Matthew", 1, 1)),
        (" 1 Corinthians  13:4 ", ("1 Corinthians", 13, 4)),
        ("13:4", None),
        ("Matthew 1", None),
        ("", None),
    ],
)
def test_sblgnt_verse_id(raw: str, expected: tuple[str, int, int] | None) -> None:
    assert sblgnt._parse_verse_id(raw) == expected
