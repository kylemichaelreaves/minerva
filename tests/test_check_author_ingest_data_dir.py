"""`check_author_ingest.py` starts when the data lives outside the repo (#1056)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "scripts" / "check_author_ingest.py"


def test_help_names_a_db_outside_the_repo(tmp_path: Path) -> None:
    out = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"],
        env=os.environ | {"MINERVA_DATA_DIR": str(tmp_path), "COLUMNS": "400"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert out.returncode == 0, out.stderr
    assert str(tmp_path / "index.sqlite") in out.stdout
