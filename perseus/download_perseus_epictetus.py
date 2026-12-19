#!/usr/bin/env python3
"""Download Epictetus's Discourses + Enchiridion from Perseus.

Two Perseus dltext IDs cover the work bilingually:
  * `Perseus:text:1999.01.0235` — Schenkl Greek edition. Contains
    Dissertationes + Enchiridion + Fragments in one TEI file.
  * `Perseus:text:1999.01.0237` — George Long 1877 English. Same
    packaging (Discourses + Enchiridion + Fragments).

(Perseus also has 1999.01.0236 which is the Higginson English
Enchiridion-only edition; we pick the Long edition because it
covers all three component works.)

Output:
    data/epictetus/raw/discourses_grc.xml
    data/epictetus/raw/discourses_en.xml

Run: uv run python perseus/download_perseus_epictetus.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _dl import Bundle, dltext_main, download_one

BUNDLES: dict[str, Bundle] = {
    "grc": ("Greek", [("Perseus:text:1999.01.0235", "discourses_grc")]),
    "en": ("English", [("Perseus:text:1999.01.0237", "discourses_en")]),
}

USER_AGENT = "minerva-corpus-fetch/1.0 (+local research; respects Perseus terms)"


def main() -> int:
    return dltext_main(
        description=__doc__,
        bundles=BUNDLES,
        default_lang="both",
        default_out=Path(__file__).resolve().parents[1] / "data" / "epictetus" / "raw",
        filename=lambda stem: f"{stem}.xml",
        download_one_fn=download_one,
        user_agent=USER_AGENT,
    )


if __name__ == "__main__":
    raise SystemExit(main())
