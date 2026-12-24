"""Detect a running ``minerva serve`` bound to the corpus index DB.

The server holds an ``flock`` on ``<db>.serve.lock`` for as long as it runs. The
system drops it however the process ends, a crash or ``kill -9`` included, so a
leftover file means nothing. The pid inside is only for the message: asking
whether it exists refused to start a server because a lock from before a reboot
matched another program's pid (#1086).
"""

from __future__ import annotations

import fcntl
import os
from pathlib import Path
from typing import TextIO


def serve_lock_path(db: Path) -> Path:
    return db.with_name(db.name + ".serve.lock")


def write_serve_lock(db: Path, *, host: str, port: int) -> TextIO:
    """Take the lock and return it. Keep the result: closing it lets go.

    Raises ``BlockingIOError`` when another server holds it."""

    # Append mode: opening with "w" would wipe the holder's details first.
    lock = serve_lock_path(db).open("a", encoding="utf-8")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.close()
        raise
    lock.truncate(0)
    lock.write(f"{os.getpid()}\n{host}\n{port}\n")
    lock.flush()
    return lock


def clear_serve_lock(lock: TextIO) -> None:
    """Let go of the lock. The file stays, empty: deleting it would let a
    server that had just opened it lock a file nobody else can see."""

    lock.truncate(0)
    lock.close()


def find_running_server(db: Path) -> str | None:
    """Return a human-readable description when a live server holds ``db``."""

    try:
        lock = serve_lock_path(db).open(encoding="utf-8")
    except FileNotFoundError:
        return None
    with lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except BlockingIOError:
            details = lock.read().split()
        else:
            return None
    if len(details) != 3:
        return "still starting"
    pid, host, port = details
    return f"pid {pid} on {host}:{port}"
