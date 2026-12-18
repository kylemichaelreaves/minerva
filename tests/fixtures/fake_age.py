"""Stand-in for `age` and `age-keygen` in the off-site snapshot tests (#964).

CI has no `age` binary, so the scripts' encryption plumbing is tested against
this, the way `fake_aws.py` stands in for the AWS CLI. It is not encryption:
it proves the scripts pass the recipient, hand over the identity, refuse a
wrong key and keep ciphertext and plaintext apart. One test in
`tests/test_snapshot_offsite.py` runs the real `age` when it is installed.

Keys: the identity `AGE-SECRET-KEY-1<X>` has the public key `age1<x>` (the
suffix lower-cased), which `age-keygen -y` prints. A "ciphertext" is the line
`fake-age <recipient>` followed by the plaintext; decrypting with an identity
whose public key differs exits 1, as the real tool does.

Invoked as `age` (`-r R -o OUT [IN]`, `-d -i ID [--] IN`) or as `age-keygen`
(`-y FILE`), chosen by the wrapper scripts the tests write.
"""

from __future__ import annotations

import sys
from pathlib import Path

HEADER = b"fake-age "


def _public(identity_file: str) -> str:
    for line in Path(identity_file).read_text().splitlines():
        if line.startswith("AGE-SECRET-KEY-1"):
            return "age1" + line[len("AGE-SECRET-KEY-1") :].lower()
    raise SystemExit("age-keygen: no identity found")


def _flag(args: list[str], name: str) -> str | None:
    return args[args.index(name) + 1] if name in args else None


def main(argv: list[str]) -> int:
    tool, args = argv[0], argv[1:]
    if tool == "age-keygen":
        print(_public(args[args.index("-y") + 1]))
        return 0
    values = {_flag(args, f) for f in ("-r", "-o", "-i")}
    rest = [a for a in args if a not in values and not a.startswith("-")]
    data = Path(rest[0]).read_bytes() if rest else sys.stdin.buffer.read()
    if "-d" in args:
        head, _, body = data.partition(b"\n")
        if head != HEADER + _public(_flag(args, "-i")).encode():
            print("age: error: no identity matched any of the recipients", file=sys.stderr)
            return 1
        sys.stdout.buffer.write(body)
        return 0
    out = HEADER + _flag(args, "-r").encode() + b"\n" + data
    Path(_flag(args, "-o")).write_bytes(out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
