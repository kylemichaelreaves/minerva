"""Stand-in for the `aws` CLI in the off-site snapshot tests.

Implements only what scripts/snapshot-offsite.sh, snapshot-restore.sh and
snapshot-db.sh call: `aws [--profile P] s3 cp SRC DST [--recursive]
[--exclude PAT] [--storage-class CLASS] [--only-show-errors]` (DST may be `-`, stdout) and
`aws [--profile P] s3 ls [--recursive] URL`. An `s3://bucket/key` URL maps to
`$FAKE_S3_ROOT/bucket/key`. Listings print each object's mtime as its
LastModified, so a test can age an upload with `os.utime`.

`s3 ls --recursive` prints full keys from the bucket root, as the real CLI
was measured to on 2026-12-18 (`snapshots/<name>/OFFSITE.txt`).

Each invocation is appended to `$FAKE_S3_ROOT/calls.log`, so a test can see
the profile and the upload order. With `FAKE_AWS_FAIL_ON=<substring>`, a
`cp` whose destination contains that substring exits 1 without writing, to
simulate a failed upload.

`s3 ls` behaves as the real CLI was measured to on 2026-12-18: a key is
matched by PREFIX (`ls .../OFFSITE` lists `OFFSITE.txt`), nothing matching
exits 1, and a real error exits 254. `FAKE_AWS_LS_FAIL=1` makes every `ls`
fail that way, like an AccessDenied or a network error.
`FAKE_AWS_LS_RECURSIVE_FAIL=1` fails only the `--recursive` ones, so a test can
let a push succeed and then lose the bucket listing that follows it.

`FAKE_AWS_POPULATE=<dir>` writes `<dir>/intruder` during a recursive
download, standing in for something else filling the restore destination
while the download runs. `FAKE_AWS_TOUCH=<file>` creates that file during a
recursive upload, standing in for a user who acts while one runs.
"""

from __future__ import annotations

import fnmatch
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ["FAKE_S3_ROOT"])
VALUE_FLAGS = ("--exclude", "--storage-class")


def _local(url: str) -> Path:
    assert url.startswith("s3://"), url
    return ROOT / url[len("s3://") :]


def _line(p: Path, name: str) -> str:
    stamp = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    return f"{stamp} {p.stat().st_size} {name}"


def _cp(args: list[str]) -> int:
    recursive = "--recursive" in args
    excludes = [args[i + 1] for i, a in enumerate(args) if a == "--exclude"]
    positional = [
        a
        for i, a in enumerate(args)
        if not a.startswith("--") and (i == 0 or args[i - 1] not in VALUE_FLAGS)
    ]
    src, dst = positional
    fail_on = os.environ.get("FAKE_AWS_FAIL_ON")
    if fail_on and fail_on in dst:
        print(f"upload failed: {dst}", file=sys.stderr)
        return 1
    if dst.startswith("s3://"):
        target = _local(dst)
        if recursive:
            touch = os.environ.get("FAKE_AWS_TOUCH")
            if touch:
                Path(touch).touch()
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
        populate = os.environ.get("FAKE_AWS_POPULATE")
        if populate:
            Path(populate).mkdir(parents=True, exist_ok=True)
            (Path(populate) / "intruder").write_text("not ours")
        return 0
    if not source.is_file():
        print(f"fatal error: 404 {src}", file=sys.stderr)
        return 1
    if dst == "-":
        sys.stdout.buffer.write(source.read_bytes())
        return 0
    shutil.copyfile(source, dst)
    return 0


def _ls(args: list[str]) -> int:
    recursive = "--recursive" in args
    if os.environ.get("FAKE_AWS_LS_FAIL") or (
        recursive and os.environ.get("FAKE_AWS_LS_RECURSIVE_FAIL")
    ):
        print("An error occurred (AccessDenied) when calling ListObjectsV2", file=sys.stderr)
        return 254
    url = next(a for a in args if not a.startswith("--"))
    path = _local(url)
    if recursive:
        bucket = ROOT / url[len("s3://") :].split("/", 1)[0]
        hits = sorted(p for p in path.rglob("*") if p.is_file()) if path.is_dir() else []
        for p in hits:
            print(_line(p, str(p.relative_to(bucket))))
        return 0 if hits else 1
    if url.endswith("/"):
        if not path.is_dir():
            return 1
        for p in sorted(path.iterdir()):
            print(f"                           PRE {p.name}/" if p.is_dir() else _line(p, p.name))
        return 0
    hits = (
        sorted(p for p in path.parent.iterdir() if p.is_file() and p.name.startswith(path.name))
        if path.parent.is_dir()
        else []
    )
    for p in hits:
        print(_line(p, p.name))
    return 0 if hits else 1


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
