#!/usr/bin/env python3
"""Download the King James Bible (1611) as OSIS XML.

The KJV / Authorized Version is the canonical English scripture target
for British philosophers (Hobbes, Locke, Hume).

Source: gratis-bible (``github.com/gratis-bible/bible``). OSIS 2.1.1
XML, single file per edition. Public domain.

Output: ``data/kjv/raw_eng/kjv.xml``.
"""

from __future__ import annotations

from pathlib import Path

from _download import make_fetcher, run_single_download

REPO_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_URL = "https://raw.githubusercontent.com/gratis-bible/bible/master/en/kjv.xml"

_fetch = make_fetcher()


def main() -> int:
    return run_single_download(
        description=__doc__,
        banner="King James Bible 1611 (OSIS XML)",
        url=DEFAULT_URL,
        out=REPO_ROOT / "data" / "kjv" / "raw_eng",
        filename="kjv.xml",
        fetch=_fetch,
    )


if __name__ == "__main__":
    raise SystemExit(main())
