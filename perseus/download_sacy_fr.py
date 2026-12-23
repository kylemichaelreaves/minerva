#!/usr/bin/env python3
"""Download the Lemaistre de Sacy French Bible as OSIS XML.

The gratis-bible distribution ``fr/sacc.xml`` is the 1759 revised
edition of Sacy's original 1696 Port-Royal translation. 66 books: the
file lacks the deuterocanon. Run ``scripts/clean-sacy-fra.py`` on it before
``minerva ingest``, since some of its verse ids are wrong (#1027).

Source: gratis-bible (``github.com/gratis-bible/bible``). OSIS 2.1.1
XML, single file per edition. Public domain.

Output: ``data/sacy/raw_fra/sacy.xml``.
"""

from __future__ import annotations

from pathlib import Path

from _download import make_fetcher, run_single_download

REPO_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_URL = "https://raw.githubusercontent.com/gratis-bible/bible/master/fr/sacc.xml"

_fetch = make_fetcher()


def main() -> int:
    return run_single_download(
        description=__doc__,
        banner="Lemaistre de Sacy (OSIS XML)",
        url=DEFAULT_URL,
        out=REPO_ROOT / "data" / "sacy" / "raw_fra",
        filename="sacy.xml",
        fetch=_fetch,
    )


if __name__ == "__main__":
    raise SystemExit(main())
