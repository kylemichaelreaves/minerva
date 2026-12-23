"""`$MINERVA_DATA_DIR` moves every data-path default together (#1034).

`scripts/snapshot-db.sh` has honoured the variable since #653. The CLI did
not, so with it set a snapshot covered one database and the write after it
landed in another. Defaults are resolved at import, so each case runs in a
fresh interpreter.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from minerva.paths import REPO_ROOT, display_path

_FILES = {
    "DEFAULT_DB": "index.sqlite",
    "DEFAULT_CONVERSATIONS_DB": "conversations.sqlite",
    "DEFAULT_TRANSLATIONS_DB": "translations.sqlite",
    "DEFAULT_CONCEPT_CACHE_DB": "concept_cache.sqlite",
    "DEFAULT_METRICS_DB": "metrics.sqlite",
    "DEFAULT_CHUNKS": "chunks.jsonl",
}


def _python(code: str, data_dir: str | None) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k != "MINERVA_DATA_DIR"}
    if data_dir is not None:
        env["MINERVA_DATA_DIR"] = data_dir
    return subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)


def _defaults(data_dir: str | None) -> dict[str, str]:
    code = (
        "import json; from minerva.cli import _shared as s; from minerva import ingest\n"
        f"d = {{k: str(getattr(s, k)) for k in {sorted(_FILES)!r}}}\n"
        "d['DEFAULT_OUTPUT'] = str(ingest.DEFAULT_OUTPUT)\n"
        "print(json.dumps(d))"
    )
    res = _python(code, data_dir)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def _expected(root: Path) -> dict[str, str]:
    return {k: str(root / f) for k, f in _FILES.items()} | {
        "DEFAULT_OUTPUT": str(root / "chunks.jsonl")
    }


def test_every_default_follows_the_variable(tmp_path: Path) -> None:
    assert _defaults(str(tmp_path)) == _expected(tmp_path)


@pytest.mark.parametrize("value", [None, ""])
def test_unset_or_empty_means_the_checkout(value: str | None) -> None:
    """Empty counts as unset, as it does for `${MINERVA_DATA_DIR:-…}` in the
    snapshot scripts."""

    assert _defaults(value) == _expected(REPO_ROOT / "data")


@pytest.mark.parametrize("command", ["index", "serve", "ingest"])
def test_help_renders_with_a_data_dir_outside_the_checkout(command: str, tmp_path: Path) -> None:
    """The help strings used `relative_to(REPO_ROOT)`, which raises for a
    path outside it and would have broken every command, not just `--help`."""

    code = (
        f"from minerva.cli import build_parser; build_parser().parse_args([{command!r}, '--help'])"
    )
    res = _python(code, str(tmp_path))
    assert res.returncode == 0, res.stderr


def test_an_explicit_db_still_wins(tmp_path: Path) -> None:
    code = (
        "from minerva.cli import build_parser\n"
        "print(build_parser().parse_args(['index', '--db', '/x/y.sqlite']).db)"
    )
    assert _python(code, str(tmp_path)).stdout.strip() == "/x/y.sqlite"


def test_display_path_is_short_inside_the_checkout_and_absolute_outside(tmp_path: Path) -> None:
    assert display_path(REPO_ROOT / "data" / "index.sqlite") == "data/index.sqlite"
    assert display_path(tmp_path / "index.sqlite") == str(tmp_path / "index.sqlite")
