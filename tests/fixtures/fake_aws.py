"""Stand-in for the `aws` CLI in the off-site snapshot tests.

Implements only what scripts/snapshot-offsite.sh and snapshot-restore.sh
call: `aws [--profile P] s3 cp SRC DST [--recursive] [--exclude PAT]
[--only-show-errors]` and `aws [--profile P] s3 ls URL`. An `s3://bucket/key`
URL maps to `$FAKE_S3_ROOT/bucket/key`.

Each invocation is appended to `$FAKE_S3_ROOT/calls.log`, so a test can see
the profile and the upload order. With `FAKE_AWS_FAIL_ON=<substring>`, a
`cp` whose destination contains that substring exits 1 without writing, to
simulate a failed upload.
"""

from __future__ import annotations

import fnmatch
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(os.environ["FAKE_S3_ROOT"])


def _local(url: str) -> Path:
    assert url.startswith("s3://"), url
    return ROOT / url[len("s3://") :]


def _cp(args: list[str]) -> int:
    recursive = "--recursive" in args
    excludes = [args[i + 1] for i, a in enumerate(args) if a == "--exclude"]
    positional = [
        a
        for i, a in enumerate(args)
        if not a.startswith("--") and (i == 0 or args[i - 1] != "--exclude")
    ]
    src, dst = positional
    fail_on = os.environ.get("FAKE_AWS_FAIL_ON")
    if fail_on and fail_on in dst:
        print(f"upload failed: {dst}", file=sys.stderr)
        return 1
    if dst.startswith("s3://"):
        target = _local(dst)
        if recursive:
            for f in sorted(Path(src).iterdir()):
                if any(fnmatch.fnmatch(f.name, p) for p in excludes):
                    continue
                if fail_on and fail_on in f"{dst.rstrip('/')}/{f.name}":
                    # The real CLI keeps going and exits 1 at the end.
                    print(f"upload failed: {f.name}", file=sys.stderr)
                    return 1
                (target / f.name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(f, target / f.name)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
        return 0
    source = _local(src)
    if recursive:
        if not source.is_dir():
            return 0  # the real CLI copies nothing and exits 0
        Path(dst).mkdir(parents=True, exist_ok=True)
        for f in sorted(source.iterdir()):
            shutil.copyfile(f, Path(dst) / f.name)
        return 0
    if not source.is_file():
        print(f"fatal error: 404 {src}", file=sys.stderr)
        return 1
    shutil.copyfile(source, dst)
    return 0


def _ls(args: list[str]) -> int:
    url = args[0]
    path = _local(url)
    if url.endswith("/"):
        if not path.is_dir():
            return 1
        for p in sorted(path.iterdir()):
            print(
                f"                           PRE {p.name}/"
                if p.is_dir()
                else f"2026-01-01 00:00:00 {p.stat().st_size} {p.name}"
            )
        return 0
    if path.is_file():
        print(f"2026-01-01 00:00:00 {path.stat().st_size} {path.name}")
        return 0
    return 1


def main(argv: list[str]) -> int:
    ROOT.mkdir(parents=True, exist_ok=True)
    with (ROOT / "calls.log").open("a") as log:
        log.write(" ".join(argv) + "\n")
    args = list(argv)
    while args and args[0] == "--profile":
        args = args[2:]
    if args[:2] == ["s3", "cp"]:
        return _cp(args[2:])
    if args[:2] == ["s3", "ls"]:
        return _ls(args[2:])
    print(f"fake aws: unsupported {argv}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
