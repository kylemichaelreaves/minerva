"""Off-site snapshot copies: `scripts/snapshot-offsite.sh`, `scripts/snapshot-restore.sh`
and the push-before-prune hook in `scripts/snapshot-db.sh` (#962).

The `aws` CLI is replaced by `tests/fixtures/fake_aws.py`, which stores
"S3" objects under a temp directory. What these tests cover is the scripts'
own logic: what gets compressed and checksummed, the order of uploads, what
counts as a complete off-site copy, and that a failed upload never costs the
local snapshot. The real bucket was exercised by hand on 2026-12-18
(see docs/snapshot-offsite-backup-plan.md).
"""

from __future__ import annotations

import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
OFFSITE = REPO / "scripts" / "snapshot-offsite.sh"
RESTORE = REPO / "scripts" / "snapshot-restore.sh"
SNAPSHOT_DB = REPO / "scripts" / "snapshot-db.sh"
FAKE_AWS = REPO / "tests" / "fixtures" / "fake_aws.py"

REMOTE = "s3://bucket/snapshots"
NAME = "20260101T000000Z-pre-alpha"

pytestmark = pytest.mark.skipif(
    not (shutil.which("zstd") and shutil.which("sqlite3")),
    reason="zstd and sqlite3 CLIs required",
)


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    aws = bin_dir / "aws"
    aws.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE_AWS}" "$@"\n')
    aws.chmod(0o755)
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


def _snapshot(env: dict[str, str], name: str = NAME) -> Path:
    """A snapshot directory shaped like snapshot-db.sh's output, with a real DB."""

    d = Path(env["MINERVA_DATA_DIR"]) / "snapshots" / name
    d.mkdir(parents=True)
    conn = sqlite3.connect(d / "index.sqlite")
    conn.execute("CREATE TABLE chunks (id INTEGER PRIMARY KEY, text TEXT)")
    conn.executemany("INSERT INTO chunks (text) VALUES (?)", [("lorem ipsum " * 50,)] * 200)
    conn.commit()
    conn.close()
    (d / "conversations.sqlite").write_bytes(b"chat history" * 100)
    (d / "chunks.jsonl").write_text('{"id": 1}\n' * 100)
    (d / "manifest.txt").write_text(f"reason: {name.split('-', 1)[1]}\n")
    (d / "index.sqlite-shm").write_bytes(b"\0" * 32768)
    (d / "index.sqlite-wal").write_bytes(b"")
    return d


def _run(script: Path, *args: str, env: dict[str, str], ok: bool = True, **extra: str):
    res = subprocess.run([str(script), *args], env={**env, **extra}, capture_output=True, text=True)
    if ok:
        assert res.returncode == 0, res.stdout + res.stderr
    return res


def _remote(env: dict[str, str], name: str = NAME) -> Path:
    return Path(env["FAKE_S3_ROOT"]) / "bucket" / "snapshots" / name


def _calls(env: dict[str, str]) -> list[str]:
    log = Path(env["FAKE_S3_ROOT"]) / "calls.log"
    return log.read_text().splitlines() if log.exists() else []


# --- upload -----------------------------------------------------------------


def test_upload_compresses_every_file_and_checksums_the_originals(env) -> None:
    snap = _snapshot(env)
    _run(OFFSITE, str(snap), env=env)

    remote = _remote(env)
    names = sorted(p.name for p in remote.iterdir())
    assert names == [
        "OFFSITE.txt",
        "SHA256SUMS",
        "chunks.jsonl.zst",
        "conversations.sqlite.zst",
        "index.sqlite-wal.zst",
        "index.sqlite.zst",
        "manifest.txt.zst",
    ], "-shm is runtime state and is skipped; everything else goes"
    sums = (remote / "SHA256SUMS").read_text()
    assert "conversations.sqlite" in sums and ".zst" not in sums
    assert "--long=27" in (remote / "OFFSITE.txt").read_text()


def test_upload_writes_the_completion_marker_last(env) -> None:
    """OFFSITE.txt marks a complete copy, so nothing may follow it. A copy
    interrupted mid-upload must not look restorable."""

    _run(OFFSITE, str(_snapshot(env)), env=env)
    cps = [c for c in _calls(env) if " s3 cp " in f" {c} "]
    assert cps[-1].split()[-1].endswith("/OFFSITE.txt")
    assert all("OFFSITE.txt" not in c.split()[-1] for c in cps[:-1])


def test_upload_uses_the_configured_profile(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    assert all(c.startswith("--profile minerva-backup ") for c in _calls(env))


def test_upload_skips_a_snapshot_already_off_site(env) -> None:
    """Keys are never overwritten: the backup user cannot delete, and the
    bucket is versioned, so a second copy would only cost money."""

    snap = _snapshot(env)
    _run(OFFSITE, str(snap), env=env)
    before = len(_calls(env))
    res = _run(OFFSITE, str(snap), env=env)
    new = _calls(env)[before:]
    assert not any(" s3 cp " in f" {c} " for c in new)
    assert "already off-site" in res.stderr


def test_failed_upload_exits_nonzero_and_leaves_no_marker(env) -> None:
    snap = _snapshot(env)
    res = _run(OFFSITE, str(snap), env=env, ok=False, FAKE_AWS_FAIL_ON="index.sqlite.zst")
    assert res.returncode != 0
    assert not (_remote(env) / "OFFSITE.txt").exists()


def test_upload_requires_a_remote(env) -> None:
    snap = _snapshot(env)
    res = _run(OFFSITE, str(snap), env={**env, "MINERVA_SNAPSHOT_REMOTE": ""}, ok=False)
    assert res.returncode != 0
    assert "MINERVA_SNAPSHOT_REMOTE" in res.stderr


# --- restore ----------------------------------------------------------------


def test_restore_round_trips_byte_identical(env, tmp_path: Path) -> None:
    snap = _snapshot(env)
    _run(OFFSITE, str(snap), env=env)
    dest = tmp_path / "restored"
    res = _run(RESTORE, NAME, str(dest), env=env)

    for f in ("index.sqlite", "conversations.sqlite", "chunks.jsonl", "manifest.txt"):
        assert (dest / f).read_bytes() == (snap / f).read_bytes(), f
    assert not list(dest.glob("*.zst")), "compressed copies are removed after decompressing"
    assert "quick_check: ok" in res.stderr


def test_restore_defaults_into_the_snapshots_directory(env) -> None:
    snap = _snapshot(env)
    _run(OFFSITE, str(snap), env=env)
    shutil.rmtree(snap)
    _run(RESTORE, NAME, env=env)
    assert (Path(env["MINERVA_DATA_DIR"]) / "snapshots" / NAME / "index.sqlite").is_file()
    assert not (Path(env["MINERVA_DATA_DIR"]) / "index.sqlite").exists(), (
        "restore never writes the live DB"
    )


def test_restore_refuses_a_non_empty_destination(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    dest = tmp_path / "occupied"
    dest.mkdir()
    (dest / "something").write_text("x")
    res = _run(RESTORE, NAME, str(dest), env=env, ok=False)
    assert res.returncode != 0
    assert (dest / "something").read_text() == "x"


def test_restore_rejects_a_checksum_mismatch(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    remote_sums = _remote(env) / "SHA256SUMS"
    remote_sums.write_text(remote_sums.read_text().replace("a", "b", 1).replace("0", "1", 1))
    dest = tmp_path / "restored"
    res = _run(RESTORE, NAME, str(dest), env=env, ok=False)
    assert res.returncode != 0
    assert not dest.exists(), "a failed restore leaves nothing behind"


def test_restore_refuses_an_incomplete_copy(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    (_remote(env) / "OFFSITE.txt").unlink()
    res = _run(RESTORE, NAME, str(tmp_path / "restored"), env=env, ok=False)
    assert res.returncode != 0
    assert "incomplete" in res.stderr


def test_restore_list_names_the_remote_snapshots(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    res = _run(RESTORE, "--list", env=env)
    assert NAME in res.stdout


# --- push before prune ------------------------------------------------------


def _live_db(env: dict[str, str]) -> None:
    conn = sqlite3.connect(Path(env["MINERVA_DATA_DIR"]) / "index.sqlite")
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()


def test_rotation_pushes_a_snapshot_off_site_before_pruning_it(env) -> None:
    _live_db(env)
    _snapshot(env)
    _run(SNAPSHOT_DB, "pre-beta", env=env, MINERVA_SNAPSHOT_KEEP="1")

    assert (_remote(env) / "OFFSITE.txt").is_file()
    assert not (Path(env["MINERVA_DATA_DIR"]) / "snapshots" / NAME).exists()


def test_rotation_keeps_the_local_copy_when_the_push_fails(env) -> None:
    """The point of the hook: a failed upload must not cost the only copy."""

    _live_db(env)
    _snapshot(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=env, MINERVA_SNAPSHOT_KEEP="1", FAKE_AWS_FAIL_ON=NAME)

    assert (Path(env["MINERVA_DATA_DIR"]) / "snapshots" / NAME / "index.sqlite").is_file()
    assert "kept" in res.stderr and NAME in res.stderr


def test_rotation_without_a_remote_prunes_as_before(env) -> None:
    _live_db(env)
    _snapshot(env)
    _run(
        SNAPSHOT_DB,
        "pre-beta",
        env={**env, "MINERVA_SNAPSHOT_REMOTE": ""},
        MINERVA_SNAPSHOT_KEEP="1",
    )
    assert not (Path(env["MINERVA_DATA_DIR"]) / "snapshots" / NAME).exists()
    assert _calls(env) == []


def test_dry_run_says_it_would_push_first(env) -> None:
    _live_db(env)
    _snapshot(env)
    res = _run(
        SNAPSHOT_DB, "pre-beta", env=env, MINERVA_SNAPSHOT_KEEP="1", MINERVA_SNAPSHOT_DRY_RUN="1"
    )
    assert "off-site" in res.stderr
    assert _calls(env) == []


# --- review findings on PR #965 -------------------------------------------


def test_a_marker_lookalike_does_not_count_as_off_site(env) -> None:
    """`s3 ls` matches by prefix, so `OFFSITE.txt.bak` used to pass for the
    completion marker. Upload was skipped and rotation deleted the only copy."""

    snap = _snapshot(env)
    _remote(env).mkdir(parents=True)
    (_remote(env) / "OFFSITE.txt.bak").write_text("stale")
    res = _run(OFFSITE, str(snap), env=env)
    assert "already off-site" not in res.stderr
    assert (_remote(env) / "OFFSITE.txt").is_file()


def test_restore_rejects_a_marker_lookalike(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    (_remote(env) / "OFFSITE.txt").rename(_remote(env) / "OFFSITE.txt.bak")
    res = _run(RESTORE, NAME, str(tmp_path / "restored"), env=env, ok=False)
    assert res.returncode != 0
    assert "incomplete" in res.stderr


def test_a_listing_error_is_not_read_as_not_uploaded(env) -> None:
    """An AccessDenied or network failure must stop the upload, not start a
    full re-upload; the hook then keeps the local copy."""

    res = _run(OFFSITE, str(_snapshot(env)), env=env, ok=False, FAKE_AWS_LS_FAIL="1")
    assert res.returncode != 0
    assert not any(" s3 cp " in f" {c} " for c in _calls(env))


def test_rotation_keeps_the_local_copy_when_the_remote_cannot_be_listed(env) -> None:
    _live_db(env)
    _snapshot(env)
    _run(SNAPSHOT_DB, "pre-beta", env=env, MINERVA_SNAPSHOT_KEEP="1", FAKE_AWS_LS_FAIL="1")
    assert (Path(env["MINERVA_DATA_DIR"]) / "snapshots" / NAME / "index.sqlite").is_file()


def test_restore_rejects_a_file_not_in_the_checksums(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    (_remote(env) / "extra.bin").write_bytes(b"unverified")
    dest = tmp_path / "restored"
    res = _run(RESTORE, NAME, str(dest), env=env, ok=False)
    assert res.returncode != 0
    assert "extra.bin" in res.stderr
    assert not dest.exists()


def test_restore_says_so_when_there_is_nothing_to_decompress(env, tmp_path: Path) -> None:
    remote = _remote(env)
    remote.mkdir(parents=True)
    (remote / "SHA256SUMS").write_text("")
    (remote / "OFFSITE.txt").write_text("snapshot: x\n")
    res = _run(RESTORE, NAME, str(tmp_path / "restored"), env=env, ok=False)
    assert res.returncode != 0
    assert "no compressed files" in res.stderr


def test_restore_refuses_a_destination_filled_during_the_download(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    dest = tmp_path / "restored"
    res = _run(RESTORE, NAME, str(dest), env=env, ok=False, FAKE_AWS_POPULATE=str(dest))
    assert res.returncode != 0
    assert sorted(p.name for p in dest.iterdir()) == ["intruder"], "nothing nested inside"
    assert not (tmp_path / "restored.partial").exists()
