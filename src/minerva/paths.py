"""Repository root and data directory — single source of truth."""

from __future__ import annotations

import os
from pathlib import Path

# `paths.py` lives at src/minerva/paths.py → parents[2] is the repo root.
REPO_ROOT = Path(__file__).resolve().parents[2]

#: Where the databases and `chunks.jsonl` live: ``$MINERVA_DATA_DIR``, or the
#: checkout's own ``data/``. An empty value counts as unset. This is the rule
#: `scripts/snapshot-db.sh` uses, and it has to stay the same rule: a snapshot
#: only protects a write that lands in the database it copied (#1034).
#:
#: It does not move the source texts. The ingest registry reads those from the
#: checkout, where the committed ones are.
DATA_DIR = Path(os.environ.get("MINERVA_DATA_DIR") or REPO_ROOT / "data")


def display_path(path: Path) -> str:
    """*path* relative to the checkout when it is inside it, else as given."""

    return str(path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path)
