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

import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
OFFSITE = REPO / "scripts" / "snapshot-offsite.sh"
RESTORE = REPO / "scripts" / "snapshot-restore.sh"
SNAPSHOT_DB = REPO / "scripts" / "snapshot-db.sh"
FAKE_AWS = REPO / "tests" / "fixtures" / "fake_aws.py"
FAKE_AGE = REPO / "tests" / "fixtures" / "fake_age.py"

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
    assert "encryption: none" in (remote / "OFFSITE.txt").read_text()


def test_upload_writes_the_completion_marker_last(env) -> None:
    """OFFSITE.txt marks a complete copy, so nothing may follow it. A copy
    interrupted mid-upload must not look restorable."""

    _run(OFFSITE, str(_snapshot(env)), env=env)
    cps = [c for c in _calls(env) if " s3 cp " in f" {c} "]
    assert cps[-1].split()[-1].endswith("/OFFSITE.txt")
    assert all("OFFSITE.txt" not in c.split()[-1] for c in cps[:-1])


def test_snapshot_files_go_to_glacier_ir_and_the_marker_does_not(env) -> None:
    """Straight to the cheap class, not via 30 days at the Standard rate. The
    marker is read on every restore, so it stays in Standard (#1080)."""

    _run(OFFSITE, str(_snapshot(env)), env=env)
    (upload,) = _recursive_cps(env)
    assert "--storage-class GLACIER_IR" in upload
    marker = [c for c in _calls(env) if c.endswith("/OFFSITE.txt") and " cp " in c]
    assert marker and all("--storage-class" not in c for c in marker)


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


# --- client-side encryption (#964) ------------------------------------------

FAKE_SECRET = "AGE-SECRET-KEY-1TESTKEY"
FAKE_PUBLIC = "age1testkey"


def _encrypted_push(env: dict[str, str]) -> Path:
    snap = _snapshot(env)
    _run(OFFSITE, str(snap), env=env, MINERVA_SNAPSHOT_AGE_RECIPIENT=FAKE_PUBLIC)
    return snap


def test_encrypted_upload_sends_only_age_files_and_names_the_recipient(env) -> None:
    _encrypted_push(env)
    remote = _remote(env)
    payload = sorted(
        p.name for p in remote.iterdir() if p.name not in ("OFFSITE.txt", "SHA256SUMS")
    )
    assert payload and all(n.endswith(".zst.age") for n in payload), payload
    assert f"encryption: age -r {FAKE_PUBLIC}" in (remote / "OFFSITE.txt").read_text()


def test_upload_refuses_a_recipient_that_is_not_an_age_key(env) -> None:
    res = _run(
        OFFSITE,
        str(_snapshot(env)),
        env=env,
        ok=False,
        MINERVA_SNAPSHOT_AGE_RECIPIENT="ssh-ed25519 AAAA",
    )
    assert res.returncode != 0
    assert "age1" in res.stderr
    assert not _remote(env).exists()


def test_encrypted_restore_with_an_identity_file(env, tmp_path: Path) -> None:
    snap = _encrypted_push(env)
    key = tmp_path / "key.txt"
    key.write_text(f"# created: test\n{FAKE_SECRET}\n")
    dest = tmp_path / "restored"
    _run(RESTORE, NAME, str(dest), env=env, MINERVA_SNAPSHOT_AGE_IDENTITY=str(key))
    for f in ("index.sqlite", "conversations.sqlite", "chunks.jsonl"):
        assert (dest / f).read_bytes() == (snap / f).read_bytes(), f
    assert not list(dest.glob("*.age")), "ciphertext is removed after decrypting"


def test_encrypted_restore_reads_the_key_from_a_pipe(env, tmp_path: Path) -> None:
    """The password-manager path: `op read … | snapshot-restore.sh <name>`."""

    snap = _encrypted_push(env)
    dest = tmp_path / "restored"
    res = subprocess.run(
        [str(RESTORE), NAME, str(dest)],
        env=env,
        input=FAKE_SECRET + "\n",
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    assert (dest / "conversations.sqlite").read_bytes() == (
        snap / "conversations.sqlite"
    ).read_bytes()


def test_a_wrong_key_fails_before_the_download(env, tmp_path: Path) -> None:
    _encrypted_push(env)
    key = tmp_path / "other.txt"
    key.write_text("AGE-SECRET-KEY-1SOMEONEELSE\n")
    before = len(_calls(env))
    dest = tmp_path / "restored"
    res = _run(RESTORE, NAME, str(dest), env=env, ok=False, MINERVA_SNAPSHOT_AGE_IDENTITY=str(key))
    assert res.returncode != 0
    assert "does not match" in res.stderr
    assert not any("--recursive" in c for c in _calls(env)[before:]), "nothing downloaded"
    assert not dest.exists() and not (tmp_path / "restored.partial").exists()


def test_an_encrypted_copy_with_no_key_is_refused(env, tmp_path: Path) -> None:
    _encrypted_push(env)
    res = subprocess.run(
        [str(RESTORE), NAME, str(tmp_path / "restored")],
        env=env,
        input="",
        capture_output=True,
        text=True,
    )
    assert res.returncode != 0
    assert "no private key" in res.stderr


def test_an_unencrypted_copy_never_asks_for_a_key(env, tmp_path: Path) -> None:
    """Copies made before #964 must still restore with no key at all."""

    _run(OFFSITE, str(_snapshot(env)), env=env)
    res = subprocess.run(
        [str(RESTORE), NAME, str(tmp_path / "restored")],
        env=env,
        input="not a key\n",
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr


@pytest.mark.skipif(
    not shutil.which("age", path="/opt/homebrew/bin:/usr/local/bin:/usr/bin"),
    reason="real age not installed",
)
def test_real_age_round_trip(env, tmp_path: Path) -> None:
    """The fake proves the plumbing; this proves the real tool accepts the
    flags, the `--` and the identity handed over through a pipe."""

    real_bin = Path(shutil.which("age", path="/opt/homebrew/bin:/usr/local/bin:/usr/bin")).parent
    for tool in ("age", "age-keygen"):
        (Path(env["PATH"].split(":")[0]) / tool).unlink()
    env = {**env, "PATH": f"{env['PATH'].split(':')[0]}:{real_bin}:/usr/bin:/bin"}
    key = tmp_path / "real.key"
    subprocess.run([str(real_bin / "age-keygen"), "-o", str(key)], check=True, capture_output=True)
    public = subprocess.run(
        [str(real_bin / "age-keygen"), "-y", str(key)], check=True, capture_output=True, text=True
    ).stdout.strip()

    snap = _snapshot(env)
    _run(OFFSITE, str(snap), env=env, MINERVA_SNAPSHOT_AGE_RECIPIENT=public)
    blob = (_remote(env) / "conversations.sqlite.zst.age").read_bytes()
    assert blob.startswith(b"age-encryption.org/v1"), "real age ciphertext"

    dest = tmp_path / "restored"
    res = subprocess.run(
        [str(RESTORE), NAME, str(dest)],
        env=env,
        input=key.read_text(),
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    for f in ("index.sqlite", "conversations.sqlite"):
        assert (dest / f).read_bytes() == (snap / f).read_bytes(), f


# --- off-site staleness warning (#966) ---------------------------------------

DAY = 86400


def _age_upload(env: dict[str, str], days: int) -> None:
    then = time.time() - days * DAY
    for p in _remote(env).iterdir():
        os.utime(p, (then, then))


def test_no_warning_when_the_newest_copy_is_recent(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    _live_db(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=env)
    assert "warning" not in res.stderr


def test_warns_when_the_newest_copy_is_older_than_the_threshold(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    _age_upload(env, 100)
    _live_db(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=env)
    assert "over 90 days ago" in res.stderr
    assert "scripts/snapshot-offsite.sh" in res.stderr and "pre-beta" in res.stderr


def test_the_age_is_the_upload_time_not_the_snapshot_name(env) -> None:
    """The first real copy was named 2026-10-08 and uploaded 71 days later.
    Reading the name would warn while uploads are working."""

    _run(OFFSITE, str(_snapshot(env, "20200101T000000Z-ancient")), env=env)
    _live_db(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=env)
    assert "warning" not in res.stderr


def test_the_threshold_is_configurable(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    _age_upload(env, 100)
    _live_db(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=env, MINERVA_SNAPSHOT_STALE_DAYS="200")
    assert "warning" not in res.stderr


def test_an_incomplete_copy_does_not_count(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    (_remote(env) / "OFFSITE.txt").unlink()
    _live_db(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=env)
    assert "no complete off-site copy" in res.stderr


def test_a_listing_failure_warns_and_keeps_the_snapshot(env) -> None:
    _live_db(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=env, FAKE_AWS_LS_FAIL="1")
    assert "could not list" in res.stderr
    assert Path(res.stdout.strip(), "index.sqlite").is_file()


# --- the remote variable goes missing (#969) ---------------------------------


def _marker(env: dict[str, str]) -> Path:
    return Path(env["MINERVA_DATA_DIR"]) / "snapshots" / ".offsite-remote"


def test_a_confirmed_copy_records_that_off_site_is_on(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    _live_db(env)
    _run(SNAPSHOT_DB, "pre-beta", env=env)
    assert _marker(env).read_text().strip() == REMOTE


def test_warns_when_the_remote_variable_is_dropped_after_a_copy(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    _live_db(env)
    _run(SNAPSHOT_DB, "pre-beta", env=env)
    before = len(_calls(env))
    res = _run(SNAPSHOT_DB, "pre-gamma", env={**env, "MINERVA_SNAPSHOT_REMOTE": ""})
    assert "MINERVA_SNAPSHOT_REMOTE is not set" in res.stderr
    assert REMOTE in res.stderr, "names the value to put back"
    assert str(_marker(env)) in res.stderr, "names the file that turns it off"
    assert Path(res.stdout.strip(), "index.sqlite").is_file()
    assert len(_calls(env)) == before, "no AWS calls without a remote"


def test_no_warning_where_off_site_was_never_on(env) -> None:
    _live_db(env)
    res = _run(SNAPSHOT_DB, "pre-beta", env={**env, "MINERVA_SNAPSHOT_REMOTE": ""})
    assert "warning" not in res.stderr
    assert not _marker(env).exists()


@pytest.mark.parametrize("extra", [{}, {"FAKE_AWS_LS_FAIL": "1"}])
def test_an_unconfirmed_remote_is_not_recorded(env, extra: dict[str, str]) -> None:
    """An empty bucket or a failed listing proves nothing was ever copied."""

    _live_db(env)
    _run(SNAPSHOT_DB, "pre-beta", env=env, **extra)
    assert not _marker(env).exists()


# --- transfer progress for manual runs ---------------------------------------
#
# aws's progress bar shows only when stdout is a terminal and the caller is not
# snapshot-db.sh's rotation. The fake logs every argv, so the tests read the
# flag off the recursive `cp` instead of parsing a progress bar.


def _run_on_a_tty(script: Path, *args: str, env: dict[str, str], **extra: str) -> None:
    import pty
    import threading

    leader, follower = pty.openpty()

    def drain() -> None:
        # Read the terminal side so a chatty script never blocks on a full
        # pty buffer. EOF arrives as OSError on macOS once the follower closes.
        try:
            while os.read(leader, 4096):
                pass
        except OSError:
            pass

    reader = threading.Thread(target=drain, daemon=True)
    reader.start()
    try:
        res = subprocess.run(
            [str(script), *args],
            env={**env, **extra},
            stdin=subprocess.DEVNULL,
            stdout=follower,
            stderr=subprocess.PIPE,
            text=True,
            timeout=120,
        )
    finally:
        os.close(follower)
        reader.join(timeout=5)
        os.close(leader)
    assert res.returncode == 0, res.stderr


def _recursive_cps(env: dict[str, str]) -> list[str]:
    return [c for c in _calls(env) if " s3 cp " in f" {c} " and "--recursive" in c]


def test_a_manual_push_on_a_terminal_shows_progress(env) -> None:
    _run_on_a_tty(OFFSITE, str(_snapshot(env)), env=env)

    (upload,) = _recursive_cps(env)
    assert "--only-show-errors" not in upload


def test_a_push_without_a_terminal_stays_quiet(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)

    (upload,) = _recursive_cps(env)
    assert "--only-show-errors" in upload


def test_quiet_overrides_a_terminal(env) -> None:
    _run_on_a_tty(OFFSITE, str(_snapshot(env)), env=env, MINERVA_SNAPSHOT_QUIET="1")

    (upload,) = _recursive_cps(env)
    assert "--only-show-errors" in upload


def test_rotation_pushes_quietly_even_on_a_terminal(env) -> None:
    _live_db(env)
    _snapshot(env)
    _run_on_a_tty(SNAPSHOT_DB, "pre-beta", env=env, MINERVA_SNAPSHOT_KEEP="1")

    (upload,) = _recursive_cps(env)
    assert "--only-show-errors" in upload


def test_a_manual_restore_on_a_terminal_shows_progress(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    _run_on_a_tty(RESTORE, NAME, str(tmp_path / "restored"), env=env)

    upload, download = _recursive_cps(env)
    assert "--only-show-errors" in upload
    assert "--only-show-errors" not in download
    assert (tmp_path / "restored" / "index.sqlite").is_file()
