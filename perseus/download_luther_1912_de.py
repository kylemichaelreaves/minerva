#!/usr/bin/env python3
"""Download the Luther Bibel 1912 (modernized German) as OSIS XML.

The 1912 edition modernizes the orthography of Luther's 1545 translation
(Tewfel → Teufel, langes-ſ → s) and aligns chapter/verse numbering with
the standard Vulgate-derived ordering. It is the edition most post-1900
German philosophical and theological texts cite or descend from.

Source: gratis-bible (``github.com/gratis-bible/bible``). OSIS 2.1.1
XML, single file per edition. Public domain.

Output: ``data/luther_1912/raw_deu/luther_1912.xml``.
"""

from __future__ import annotations

from pathlib import Path

from _download import make_fetcher, run_single_download

REPO_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_URL = "https://raw.githubusercontent.com/gratis-bible/bible/master/de/luth1912.xml"

_fetch = make_fetcher()


def main() -> int:
    return run_single_download(
        description=__doc__,
        banner="Luther 1912 (OSIS XML)",
        url=DEFAULT_URL,
        out=REPO_ROOT / "data" / "luther_1912" / "raw_deu",
        filename="luther_1912.xml",
        fetch=_fetch,
    )


if __name__ == "__main__":
    raise SystemExit(main())
