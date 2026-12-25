"""Off-site snapshot copies: `scripts/snapshot-offsite.sh`, `scripts/snapshot-restore.sh`
and the push in `scripts/snapshot-db.sh` (#962, #1080).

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
from pathlib import Path

import pytest
from snapshot_env import FAKE_PUBLIC, REMOTE, make_env, mark_uploaded, remote_dir

REPO = Path(__file__).resolve().parents[1]
OFFSITE = REPO / "scripts" / "snapshot-offsite.sh"
RESTORE = REPO / "scripts" / "snapshot-restore.sh"
SNAPSHOT_DB = REPO / "scripts" / "snapshot-db.sh"
NAME = "20260101T000000Z-pre-alpha"

pytestmark = pytest.mark.skipif(
    not (shutil.which("zstd") and shutil.which("sqlite3")),
    reason="zstd and sqlite3 CLIs required",
)


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    """For the upload and restore scripts, whose tests mostly read the payload,
    so they opt in to an unencrypted push."""

    return {**make_env(tmp_path), "MINERVA_SNAPSHOT_PLAINTEXT": "1"}


@pytest.fixture
def db_env(env) -> dict[str, str]:
    """For `snapshot-db.sh`, which refuses to push unencrypted."""

    return {
        **env,
        "MINERVA_SNAPSHOT_AGE_RECIPIENT": FAKE_PUBLIC,
        "MINERVA_SNAPSHOT_PLAINTEXT": "",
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
    return remote_dir(env, name)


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
    assert "conversations.sqlite" in sums
    assert ".zst" not in sums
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
    assert marker
    assert all("--storage-class" not in c for c in marker)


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


def _names(env: dict[str, str]) -> set[str]:
    return {p.name for p in (Path(env["MINERVA_DATA_DIR"]) / "snapshots").iterdir()}


# --- snapshot-db.sh pushes first (#1080) -------------------------------------


def test_a_snapshot_is_in_s3_when_the_script_succeeds(db_env) -> None:
    _live_db(db_env)
    snap = Path(_run(SNAPSHOT_DB, "pre-beta", env=db_env).stdout.strip())
    assert (snap / "index.sqlite").is_file()
    assert (_remote(db_env, snap.name) / "OFFSITE.txt").is_file()
    assert (_remote(db_env, snap.name) / "index.sqlite.zst.age").is_file()


def test_a_failed_push_fails_the_run_and_deletes_nothing(db_env) -> None:
    """The caller must not go on to change the database, and nothing on stdout
    may look like a finished snapshot."""

    _live_db(db_env)
    _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, ok=False, FAKE_AWS_FAIL_ON="pre-beta")
    assert res.returncode != 0
    assert res.stdout == ""
    assert "scripts/snapshot-offsite.sh" in res.stderr
    assert NAME in _names(db_env)
    assert len(_names(db_env)) == 2


@pytest.mark.parametrize(
    ("var", "value"),
    [
        ("MINERVA_SNAPSHOT_REMOTE", ""),
        ("MINERVA_SNAPSHOT_REMOTE", "bucket/snapshots"),
        ("MINERVA_SNAPSHOT_AGE_RECIPIENT", ""),
        ("MINERVA_SNAPSHOT_AGE_RECIPIENT", "ssh-ed25519 AAAA"),
    ],
)
def test_bad_settings_fail_before_anything_is_written(db_env, var, value) -> None:
    _live_db(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env={**db_env, var: value}, ok=False)
    assert res.returncode != 0
    assert var in res.stderr
    assert "direnv exec ." in res.stderr
    assert not (Path(db_env["MINERVA_DATA_DIR"]) / "snapshots").exists()


def test_a_missing_tool_fails_before_anything_is_written(db_env, tmp_path: Path) -> None:
    """Copying the database takes a minute. Find out about `aws` before that."""

    _live_db(db_env)
    few = tmp_path / "few"
    few.mkdir()
    tools = "bash dirname tr sed ls sort head date mkdir cp cat hostname sqlite3"
    for tool in tools.split():
        found = shutil.which(tool, path="/usr/bin:/bin")
        assert found, tool
        (few / tool).symlink_to(found)
    res = _run(SNAPSHOT_DB, "pre-beta", env={**db_env, "PATH": str(few)}, ok=False)
    assert res.returncode != 0
    assert "aws not found on PATH" in res.stderr
    assert not (Path(db_env["MINERVA_DATA_DIR"]) / "snapshots").exists()


def test_only_snapshots_with_a_marker_are_deleted(db_env) -> None:
    _live_db(db_env)
    for name in (NAME, "20260102T000000Z-pre-unpushed"):
        _snapshot(db_env, name)
    mark_uploaded(db_env, NAME)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert NAME not in _names(db_env)
    assert "20260102T000000Z-pre-unpushed" in _names(db_env)
    assert "snapshot-offsite.sh" in res.stderr
    assert "pre-unpushed" in res.stderr


def test_a_marker_lookalike_does_not_allow_deletion(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    _remote(db_env).mkdir(parents=True)
    (_remote(db_env) / "OFFSITE.txt.bak").write_text("stale")
    _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert NAME in _names(db_env)


def test_an_interrupted_snapshot_is_called_incomplete(db_env) -> None:
    """`manifest.txt` is written last, so a directory without one is half a
    copy. Suggesting a push would put a truncated database in S3 for good."""

    _live_db(db_env)
    (_snapshot(db_env) / "manifest.txt").unlink()
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert NAME in _names(db_env)
    line = next(x for x in res.stderr.splitlines() if NAME in x)
    assert "incomplete" in line
    assert "snapshot-offsite.sh" not in line


def test_a_failed_copy_names_the_directory_it_leaves(db_env) -> None:
    """It can hold up to 11 GB, and only a later run would have named it."""

    (Path(db_env["MINERVA_DATA_DIR"]) / "index.sqlite").write_bytes(b"not a database" * 999)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, ok=False)
    assert res.returncode != 0
    assert res.stdout == ""
    (left,) = _names(db_env)
    line = next(x for x in res.stderr.splitlines() if left in x)
    assert "incomplete" in line
    assert "rm -rf" in res.stderr


def test_a_finished_copy_is_not_called_incomplete(db_env) -> None:
    """The push fails after the copy is whole, which has its own message."""

    _live_db(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, ok=False, FAKE_AWS_FAIL_ON="pre-beta")
    assert "push FAILED" in res.stderr
    assert "incomplete" not in res.stderr


def test_a_keep_file_added_during_the_push_counts(db_env) -> None:
    """The push takes minutes, so the scan for KEEP comes after it."""

    _live_db(db_env)
    old = _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    _run(SNAPSHOT_DB, "pre-beta", env=db_env, FAKE_AWS_TOUCH=str(old / "KEEP"))
    assert NAME in _names(db_env)


def test_a_snapshot_another_run_just_pruned_prints_no_error(db_env, tmp_path: Path) -> None:
    """The other run deletes it between the check for its manifest and the read."""

    _live_db(db_env)
    old = _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    sed = tmp_path / "bin" / "sed"
    sed.write_text(
        f'#!/bin/sh\ncase "$*" in *manifest.txt*) rm -rf "{old}" ;; esac\nexec /usr/bin/sed "$@"\n'
    )
    sed.chmod(0o755)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert f"pruning {NAME}; S3 has it" in res.stderr
    assert "No such file" not in res.stderr


def test_a_failed_listing_after_the_push_deletes_nothing(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, FAKE_AWS_LS_RECURSIVE_FAIL="1")
    assert "could not list" in res.stderr
    assert NAME in _names(db_env)


def test_a_trailing_slash_on_the_remote_still_matches(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    _run(SNAPSHOT_DB, "pre-beta", env={**db_env, "MINERVA_SNAPSHOT_REMOTE": REMOTE + "/"})
    assert NAME not in _names(db_env)


def test_a_newer_snapshot_from_another_session_is_left_alone(db_env) -> None:
    """Sessions share the directory. One that finishes its push late must not
    delete a snapshot taken after its own."""

    _live_db(db_env)
    later = "29990101T000000Z-pre-other-session"
    _snapshot(db_env, later)
    mark_uploaded(db_env, later)
    mine = Path(_run(SNAPSHOT_DB, "pre-beta", env=db_env).stdout.strip())
    assert _names(db_env) == {later, mine.name}


def test_local_only_neither_pushes_nor_deletes(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_LOCAL_ONLY="1")
    assert len(_names(db_env)) == 2
    assert _calls(db_env) == []


def test_dry_run_says_what_it_would_push(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_DRY_RUN="1")
    assert f"would push the new snapshot to {REMOTE}" in res.stderr
    assert NAME in res.stderr
    assert _calls(db_env) == []


def test_dry_run_names_a_setting_that_would_stop_a_real_run(db_env) -> None:
    _live_db(db_env)
    env = {**db_env, "MINERVA_SNAPSHOT_REMOTE": ""}
    res = _run(SNAPSHOT_DB, "pre-beta", env=env, MINERVA_SNAPSHOT_DRY_RUN="1")
    assert "would fail" in res.stderr
    assert "MINERVA_SNAPSHOT_REMOTE" in res.stderr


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


def test_a_remote_that_cannot_be_listed_fails_the_run_and_deletes_nothing(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, ok=False, FAKE_AWS_LS_FAIL="1")
    assert res.returncode != 0
    assert (Path(db_env["MINERVA_DATA_DIR"]) / "snapshots" / NAME / "index.sqlite").is_file()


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
    assert payload, payload
    assert all(n.endswith(".zst.age") for n in payload), payload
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
    assert not dest.exists()
    assert not (tmp_path / "restored.partial").exists()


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


# --- review findings on #1080 ------------------------------------------------


def test_an_upload_without_a_recipient_is_refused(env) -> None:
    """This script is the documented retry. An unencrypted push here would be
    marked complete, and nothing on this machine can delete it."""

    res = _run(OFFSITE, str(_snapshot(env)), env=env, ok=False, MINERVA_SNAPSHOT_PLAINTEXT="")
    assert res.returncode != 0
    assert "MINERVA_SNAPSHOT_AGE_RECIPIENT" in res.stderr
    assert not _remote(env).exists()


def test_an_incomplete_snapshot_is_not_uploaded(env) -> None:
    """Uploaded, it would get a completion marker, and the next run would trust
    that marker over the local copy."""

    snap = _snapshot(env)
    (snap / "manifest.txt").unlink()
    res = _run(OFFSITE, str(snap), env=env, ok=False)
    assert res.returncode != 0
    assert "incomplete" in res.stderr
    assert not _remote(env).exists()


def test_local_only_zero_means_off(db_env) -> None:
    _live_db(db_env)
    snap = Path(
        _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_LOCAL_ONLY="0").stdout.strip()
    )
    assert (_remote(db_env, snap.name) / "OFFSITE.txt").is_file()


def test_dry_run_zero_means_off(db_env) -> None:
    _live_db(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_DRY_RUN="0")
    assert Path(res.stdout.strip(), "index.sqlite").is_file()


@pytest.mark.parametrize("var", ["MINERVA_SNAPSHOT_LOCAL_ONLY", "MINERVA_SNAPSHOT_DRY_RUN"])
def test_an_unclear_switch_is_refused(db_env, var: str) -> None:
    """Both switches make the script exit 0 without a copy in S3, so a guess
    at what `false` means would be the wrong place to be lenient."""

    _live_db(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, ok=False, **{var: "false"})
    assert res.returncode != 0
    assert var in res.stderr
    assert not (Path(db_env["MINERVA_DATA_DIR"]) / "snapshots").exists()


def test_two_runs_never_share_a_directory(db_env, tmp_path: Path) -> None:
    """Same reason, same second. The second would find the first's marker,
    skip its own upload and exit 0."""

    _live_db(db_env)
    clock = tmp_path / "bin" / "date"
    clock.write_text("#!/bin/sh\necho 20260101T000000Z\n")
    clock.chmod(0o755)
    _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, ok=False)
    assert res.returncode != 0
    assert "already exists" in res.stderr


# --- the cost line (#1080) ---------------------------------------------------


def _big_remote_file(env: dict[str, str], name: str, gib: int) -> None:
    """Sparse, so it costs no disk. The fake reports st_size."""

    d = _remote(env, name)
    d.mkdir(parents=True, exist_ok=True)
    with (d / "index.sqlite.zst.age").open("wb") as f:
        f.truncate(gib * 2**30)


def test_a_run_reports_count_size_and_cost(db_env) -> None:
    """A half-uploaded copy is billed but cannot be restored, so it counts
    toward the size and not the number of snapshots."""

    _live_db(db_env)
    _big_remote_file(db_env, NAME, 100)
    mark_uploaded(db_env, NAME)
    _big_remote_file(db_env, "20260102T000000Z-pre-partial", 100)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert "off-site: 2 snapshots, 200 GB, about $0.80/month" in res.stderr
    assert "warning" not in res.stderr


def test_a_cost_past_the_threshold_warns(db_env) -> None:
    _live_db(db_env)
    _big_remote_file(db_env, NAME, 100)
    mark_uploaded(db_env, NAME)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_COST_WARN="0.25")
    assert "warning: off-site: 2 snapshots" in res.stderr
    assert "MINERVA_SNAPSHOT_COST_WARN" in res.stderr


def test_a_bad_cost_threshold_falls_back_to_five(db_env) -> None:
    """1,400 GB cost $5.60, so a fallback of six would stay silent."""

    _live_db(db_env)
    _big_remote_file(db_env, NAME, 1400)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_COST_WARN="lots")
    assert "MINERVA_SNAPSHOT_COST_WARN='lots'" in res.stderr
    assert "using 5" in res.stderr
    assert "over MINERVA_SNAPSHOT_COST_WARN ($5)" in res.stderr


# --- transfer progress for manual runs ---------------------------------------
#
# aws's progress bar shows only when stdout is a terminal and the caller is not
# snapshot-db.sh. The fake logs every argv, so the tests read the
# flag off the recursive `cp` instead of parsing a progress bar.


def _run_on_a_tty(script: Path, *args: str, env: dict[str, str], **extra: str) -> None:
    """Both streams, as in a real terminal: snapshot-db.sh sends the push's
    stdout to its own stderr, so a pipe there hid the terminal from it."""

    import pty
    import threading

    leader, follower = pty.openpty()

    seen: list[bytes] = []

    def drain() -> None:
        # Read the terminal side so a chatty script never blocks on a full
        # pty buffer. EOF arrives as OSError on macOS once the follower closes.
        try:
            while data := os.read(leader, 4096):
                seen.append(data)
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
            stderr=follower,
            timeout=120,
        )
    finally:
        os.close(follower)
        reader.join(timeout=5)
        os.close(leader)
    assert res.returncode == 0, b"".join(seen).decode(errors="replace")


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


def test_snapshot_db_pushes_quietly_even_on_a_terminal(db_env) -> None:
    _live_db(db_env)
    _run_on_a_tty(SNAPSHOT_DB, "pre-beta", env=db_env)

    (upload,) = _recursive_cps(db_env)
    assert "--only-show-errors" in upload


def test_a_manual_restore_on_a_terminal_shows_progress(env, tmp_path: Path) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    _run_on_a_tty(RESTORE, NAME, str(tmp_path / "restored"), env=env)

    upload, download = _recursive_cps(env)
    assert "--only-show-errors" in upload
    assert "--only-show-errors" not in download
    assert (tmp_path / "restored" / "index.sqlite").is_file()
