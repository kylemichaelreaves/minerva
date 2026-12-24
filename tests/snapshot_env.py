"""The environment the snapshot script tests share: a temp data directory, and
`aws`, `age` and `age-keygen` replaced by the stand-ins in `tests/fixtures/`.

Every one of these tests must run with `MINERVA_DATA_DIR` pointing at a temp
directory. Without it the scripts would snapshot, and prune, the live corpus.
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
FAKE_AWS = REPO / "tests" / "fixtures" / "fake_aws.py"
FAKE_AGE = REPO / "tests" / "fixtures" / "fake_age.py"

REMOTE = "s3://bucket/snapshots"
FAKE_PUBLIC = "age1testkey"


def make_env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    aws = bin_dir / "aws"
    aws.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_AWS}" "$@"\n')
    aws.chmod(0o755)
    for tool in ("age", "age-keygen"):
        w = bin_dir / tool
        w.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_AGE}" {tool} "$@"\n')
        w.chmod(0o755)
    data = tmp_path / "data"
    data.mkdir()
    return {
        "PATH": f"{bin_dir}:/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin",
        "HOME": str(tmp_path),
        "TMPDIR": str(tmp_path),
        "FAKE_S3_ROOT": str(tmp_path / "s3"),
        "MINERVA_DATA_DIR": str(data),
        "MINERVA_SNAPSHOT_REMOTE": REMOTE,
        "MINERVA_SNAPSHOT_AWS_PROFILE": "minerva-backup",
    }


def remote_dir(env: dict[str, str], name: str) -> Path:
    return Path(env["FAKE_S3_ROOT"]) / "bucket" / "snapshots" / name


def mark_uploaded(env: dict[str, str], name: str) -> None:
    """Make `name` a complete off-site copy, as far as the marker says."""

    d = remote_dir(env, name)
    d.mkdir(parents=True, exist_ok=True)
    (d / "OFFSITE.txt").write_text(f"snapshot: {name}\n")
