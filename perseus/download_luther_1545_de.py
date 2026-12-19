#!/usr/bin/env python3
"""Download the Luther Bibel 1545 Letzte-Hand as OSIS XML.

The 1545 Letzte-Hand edition is Luther's final revision of his 1534
Vollbibel — Frühneuhochdeutsch orthography preserved (Tewfel /
langes-ſ / -nis spellings).

Source: gratis-bible (``github.com/gratis-bible/bible``). OSIS 2.1.1
XML, single file per edition. Public domain.

Output: ``data/luther_1545/raw_deu/luther_1545.xml``.
"""

from __future__ import annotations

from pathlib import Path

from _download import make_fetcher, run_single_download

REPO_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_URL = "https://raw.githubusercontent.com/gratis-bible/bible/master/de/luth1545.xml"

_fetch = make_fetcher()


def main() -> int:
    return run_single_download(
        description=__doc__,
        banner="Luther 1545 Letzte-Hand (OSIS XML)",
        url=DEFAULT_URL,
        out=REPO_ROOT / "data" / "luther_1545" / "raw_deu",
        filename="luther_1545.xml",
        fetch=_fetch,
    )


if __name__ == "__main__":
    raise SystemExit(main())
