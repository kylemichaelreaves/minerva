#!/usr/bin/env python3
"""Download Lucretius's De Rerum Natura from Perseus.

Two Perseus dltext IDs cover the work bilingually:
  * `Perseus:text:1999.02.0130` — Munro 1860 critical Latin edition
  * `Perseus:text:1999.02.0131` — H. A. J. Munro 1864 English translation

Output:
    data/lucretius/raw/dr_natura_lat.xml
    data/lucretius/raw/dr_natura_en.xml

Run: uv run python perseus/download_perseus_lucretius.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dl import Bundle, dltext_main, download_one

BUNDLES: dict[str, Bundle] = {
    "lat": ("Latin", [("Perseus:text:1999.02.0130", "dr_natura_lat")]),
    "en": ("English", [("Perseus:text:1999.02.0131", "dr_natura_en")]),
}

USER_AGENT = "minerva-corpus-fetch/1.0 (+local research; respects Perseus terms)"


def main() -> int:
    return dltext_main(
        description=__doc__,
        bundles=BUNDLES,
        default_lang="both",
        default_out=Path(__file__).resolve().parents[1] / "data" / "lucretius" / "raw",
        filename=lambda stem: f"{stem}.xml",
        download_one_fn=download_one,
        user_agent=USER_AGENT,
        delay=2.0,
    )


if __name__ == "__main__":
    raise SystemExit(main())
