#!/usr/bin/env python3
"""PostToolUse hook (#322, check 1): warn when a just-made commit puts a
closing keyword next to an issue number.

Advisory only — never blocks. `Closes #N` is the common, *correct* case, and
only a human (or Claude, reading the surrounding sentence) can tell it apart
from the #176 kind of accident, where a paragraph *discussing* the convention
carried the same hazard aimed at the same open issue. `make check-pr-link`
is the gate that actually fails a bad PR before merge; this just surfaces the
same scan a few minutes earlier, when it is cheaper to notice.

Role: workflow
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from check_pr_link import scan_closing_refs

# A shell word: double- or single-quoted, or bare up to the next separator.
_WORD = r"""(?:"[^"]*"|'[^']*'|[^\s;&|]+)"""
_GIT_COMMIT = re.compile(rf"(?:^|[;&|]|&&)\s*git(?:\s+-C\s+(?P<dir>{_WORD}))?\s+commit\b", re.M)
_CD = re.compile(rf"(?:^|[;&|]|&&)\s*cd\s+(?P<dir>{_WORD})", re.M)
_HEREDOC_START = re.compile(r"<<-?\s*(['\"]?)(?P<tag>\w+)\1")


def _without_heredoc_bodies(command: str) -> str:
    """The command with every here-document's body dropped. A body is data:
    an issue text quoting `git commit` is not a commit (#867)."""
    kept: list[str] = []
    tag: str | None = None
    for line in command.split("\n"):
        if tag is not None:
            if line.strip() == tag:
                tag = None
            continue
        kept.append(line)
        start = _HEREDOC_START.search(line)
        if start:
            tag = start.group("tag")
    return "\n".join(kept)


def _unquote(word: str) -> Path:
    return Path(word[1:-1] if word[:1] in "\"'" else word).expanduser()


def commit_directory(command: str, cwd: Path) -> Path:
    """Where the command's `git commit` ran: the session's folder, moved by
    each `cd` before the commit, then by the commit's own `git -C`. Claude
    Code runs this hook from the session's folder, while a `cd` lasts only
    for its one command, so a bare `git log` here read the wrong repository
    whenever the commit was made after `cd` into another worktree (#867)."""
    text = _without_heredoc_bodies(command)
    commit = _GIT_COMMIT.search(text)
    here = cwd
    for cd in _CD.finditer(text, 0, commit.start() if commit else len(text)):
        here = here / _unquote(cd.group("dir"))
    if commit and commit.group("dir"):
        here = here / _unquote(commit.group("dir"))
    return here.resolve()


def should_fire(payload: dict) -> bool:
    if payload.get("tool_name") != "Bash":
        return False
    command = payload.get("tool_input", {}).get("command", "")
    if not _GIT_COMMIT.search(_without_heredoc_bodies(command)):
        return False
    response = payload.get("tool_response") or {}
    return response.get("success") is not False


def latest_commit_message(cwd: Path) -> str:
    try:
        result = subprocess.run(
            ["git", "log", "-1", "--pretty=%B"],
            capture_output=True,
            text=True,
            check=False,
            cwd=cwd,
        )
    except OSError:  # the directory the command named no longer exists
        return ""
    return result.stdout


def build_output(hits: list[int]) -> dict | None:
    if not hits:
        return None
    return {
        "systemMessage": (
            f"This commit's message closes {hits} — confirm that's intended "
            "before it reaches a PR into main (#176)."
        ),
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": (
                f"The commit just made puts a GitHub closing keyword next to "
                f"issue number(s) {hits}. Double-check this is deliberate — "
                "`make check-pr-link` verifies it before merge, but catching "
                "it now is cheaper."
            ),
        },
    }


def main() -> int:
    payload = json.load(sys.stdin)
    if not should_fire(payload):
        return 0
    cwd = Path(payload.get("cwd") or Path.cwd())
    command = payload.get("tool_input", {}).get("command", "")
    hits = sorted(scan_closing_refs(latest_commit_message(commit_directory(command, cwd))))
    output = build_output(hits)
    if output is not None:
        print(json.dumps(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
