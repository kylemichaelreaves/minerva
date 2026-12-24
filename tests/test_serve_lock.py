"""Whether a server is running is asked of the lock, not of a pid (#1086).

The old check was "does the recorded pid exist?". A lock left on 2026-12-19
matched Figma's helper app after a reboot, and `minerva serve` refused to start.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from minerva import serve_lock

_HOLD = """
import sys, time
from pathlib import Path
from minerva import serve_lock

lock = serve_lock.write_serve_lock(Path(sys.argv[1]), host="127.0.0.1", port=8123)
print("held", flush=True)
time.sleep(60)
"""


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.sqlite"


@pytest.fixture
def server(db: Path):
    """Another process that holds the lock, as `minerva serve` does."""

    proc = subprocess.Popen(
        [sys.executable, "-c", _HOLD, str(db)], stdout=subprocess.PIPE, text=True
    )
    assert proc.stdout is not None
    assert proc.stdout.readline() == "held\n"
    yield proc
    proc.kill()
    proc.wait()
    proc.stdout.close()


def test_no_lock_file_means_no_server(db: Path) -> None:
    assert serve_lock.find_running_server(db) is None


@pytest.mark.parametrize("pid", [1, os.getppid()])
def test_a_leftover_lock_whose_pid_now_belongs_to_another_program(db: Path, pid: int) -> None:
    serve_lock.serve_lock_path(db).write_text(f"{pid}\n127.0.0.1\n8000\n", encoding="utf-8")
    assert serve_lock.find_running_server(db) is None


def test_a_running_server_is_found_and_named(db: Path, server: subprocess.Popen) -> None:
    assert serve_lock.find_running_server(db) == f"pid {server.pid} on 127.0.0.1:8123"


def test_a_killed_server_no_longer_counts(db: Path, server: subprocess.Popen) -> None:
    """`kill -9` runs no cleanup, so the file stays, as after a crash."""

    server.kill()
    server.wait()
    assert serve_lock.serve_lock_path(db).read_text(encoding="utf-8")
    assert serve_lock.find_running_server(db) is None


def test_a_second_server_cannot_take_the_lock(db: Path, server: subprocess.Popen) -> None:
    """And leaves the first one's details as they were."""

    with pytest.raises(BlockingIOError):
        serve_lock.write_serve_lock(db, host="127.0.0.1", port=9000)
    assert serve_lock.find_running_server(db) == f"pid {server.pid} on 127.0.0.1:8123"


def test_a_lock_can_be_taken_again_after_it_is_cleared(db: Path) -> None:
    serve_lock.clear_serve_lock(serve_lock.write_serve_lock(db, host="h", port=1))
    assert serve_lock.find_running_server(db) is None

    lock = serve_lock.write_serve_lock(db, host="h", port=2)
    assert serve_lock.find_running_server(db) == f"pid {os.getpid()} on h:2"
    serve_lock.clear_serve_lock(lock)


def test_a_server_that_has_not_written_its_details_yet_still_counts(db: Path) -> None:
    lock = serve_lock.write_serve_lock(db, host="h", port=1)
    lock.truncate(0)
    assert serve_lock.find_running_server(db) == "still starting"
    serve_lock.clear_serve_lock(lock)
