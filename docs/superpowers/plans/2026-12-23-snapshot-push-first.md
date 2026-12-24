# Snapshots Go to S3 First — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every DB snapshot is in S3 before the change it protects starts; the laptop keeps one copy, S3 keeps all of them, and the cost stays visible.

**Architecture:** `snapshot-db.sh` calls the existing `snapshot-offsite.sh` right after taking a snapshot and fails if that fails. It then makes one recursive listing of the bucket, which decides both what may be deleted locally and what the cost line says. The bucket's expiry is removed and an AWS Budget added in a separate repo.

**Tech Stack:** bash (must run under macOS `/bin/bash` 3.2), aws CLI, zstd, age, pytest with `tests/fixtures/fake_aws.py`, Terraform.

**Spec:** `docs/superpowers/specs/2026-12-23-snapshot-push-first-design.md`

## Global Constraints

- Never run `snapshot-db.sh` in a test without `MINERVA_DATA_DIR` pointing at a temp directory. It would snapshot and prune the live corpus.
- No local snapshot is deleted unless `<remote>/<its name>/OFFSITE.txt` exists, matched by exact key.
- No script gets or needs S3 delete rights.
- `MINERVA_SNAPSHOT_KEEP` defaults to 1. `MINERVA_SNAPSHOT_COST_WARN` defaults to 5 (dollars a month). Price: $0.004 per GB-month, with 1 GB = 2^30 bytes.
- stdout carries only the snapshot path, and only on success. Everything else goes to stderr.
- `make check` passes before each commit that touches code. Run `gh` through `direnv exec /Users/kreaves/src/minerva gh …`.
- Minerva PR: base `main`, body carries `Closes #1080`, checked with `make check-pr-link PR=<n> ISSUES="1080"`.

## Review Focus

Each has a test in Task 2 or 3.

1. `aws`, `zstd` or `age` is not on PATH, or the recipient is not an `age1…` key: fail before the one-minute DB copy, not after.
2. An earlier run was interrupted during the copy, leaving a directory without `manifest.txt`: call it incomplete, and do not suggest pushing it.
3. The listing fails after a good push: delete nothing, warn, exit 0.
4. `MINERVA_SNAPSHOT_REMOTE` ends in `/`: markers still match.
5. `MINERVA_SNAPSHOT_COST_WARN` is not a number: warn and use 5.

## Files

| File | Change |
|---|---|
| `scripts/snapshot-db.sh` | settings check, push, marker-gated deletion, cost line; #966 and #969 code removed |
| `scripts/snapshot-offsite.sh` | storage class |
| `tests/snapshot_env.py` (new) | shared fake-S3 environment for the three snapshot test files |
| `tests/fixtures/fake_aws.py` | `--storage-class`, `FAKE_AWS_LS_RECURSIVE_FAIL` |
| `tests/test_snapshot_{offsite,rotation,satellite_dbs}.py` | see tasks |
| `docs/MEMORY.md`, `docs/SCRIPTS.md`, `docs/snapshot-offsite-backup-plan.md`, `.envrc.example`, `CLAUDE.md` | Task 4 |
| `kylereaves.infrastructure`: `environments/minerva-backups/`, `README.md`, workflows | Task 5 |

---

### Task 1: Upload straight to Glacier Instant Retrieval

**Files:** Modify `scripts/snapshot-offsite.sh` (the recursive `s3 cp`, and the header), `tests/fixtures/fake_aws.py`; Test `tests/test_snapshot_offsite.py`

**Interfaces:** Produces: `fake_aws.py` accepts `--storage-class X` on `cp`, and exits 254 from `s3 ls --recursive` only when `FAKE_AWS_LS_RECURSIVE_FAIL` is set.

- [ ] **Step 1: Write the failing test**

```python
def test_snapshot_files_go_to_glacier_ir_and_the_marker_does_not(env) -> None:
    _run(OFFSITE, str(_snapshot(env)), env=env)
    (upload,) = _recursive_cps(env)
    assert "--storage-class GLACIER_IR" in upload
    marker = [c for c in _calls(env) if c.endswith("/OFFSITE.txt") and " cp " in c]
    assert marker and all("--storage-class" not in c for c in marker)
```

- [ ] **Step 2:** Run `.venv/bin/python -m pytest tests/test_snapshot_offsite.py -q -k glacier_ir`. Expected: FAIL on the first assert.
- [ ] **Step 3:** Add `--storage-class GLACIER_IR` to the recursive upload only. In the fake, `_cp` must skip the values of both `--exclude` and `--storage-class` when collecting positional arguments. Add the recursive-listing failure.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest tests/test_snapshot_offsite.py -q`. Expected: all pass.
- [ ] **Step 5:** Commit: `feat(snapshots): upload straight to Glacier Instant Retrieval`.

### Task 2: Push first, then delete only what S3 has

**Files:** Modify `scripts/snapshot-db.sh`; Create `tests/snapshot_env.py`; Modify all three `tests/test_snapshot_*.py`

**Interfaces:**
- Consumes: Task 1's fake.
- Produces in `tests/snapshot_env.py`: `REMOTE: str`, `FAKE_PUBLIC: str`, `make_env(tmp_path: Path) -> dict[str, str]` (today's `env` fixture body), and `mark_uploaded(env, name: str) -> None`, which writes `OFFSITE.txt` for `name` in the fake bucket.
- Produces in `snapshot-db.sh`: a variable `offsite_listing` holding the one `s3 ls --recursive` output (lines are `<date> <time> <size> <key>`), empty if it failed. Task 3 reads it.

- [ ] **Step 1: Set up the shared environment.** Move the fixture body and constants to `tests/snapshot_env.py`. In `test_snapshot_offsite.py`, add a `db_env` fixture: `env` plus `MINERVA_SNAPSHOT_AGE_RECIPIENT=FAKE_PUBLIC`. Every `SNAPSHOT_DB` test uses `db_env`; `OFFSITE` and `RESTORE` tests keep `env`. The rotation tests move to the same environment, with `mark_uploaded` for each existing fake snapshot. The satellite tests add `MINERVA_SNAPSHOT_LOCAL_ONLY=1`.

- [ ] **Step 2: Write the failing tests** in `test_snapshot_offsite.py`. `_names(env)` is a helper returning the directory names under `data/snapshots`.

```python
def test_a_snapshot_is_in_s3_when_the_script_succeeds(db_env) -> None:
    _live_db(db_env)
    snap = Path(_run(SNAPSHOT_DB, "pre-beta", env=db_env).stdout.strip())
    assert (snap / "index.sqlite").is_file()
    assert (_remote(db_env, snap.name) / "OFFSITE.txt").is_file()
    assert (_remote(db_env, snap.name) / "index.sqlite.zst.age").is_file()


def test_a_failed_push_fails_the_run_and_deletes_nothing(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, ok=False, FAKE_AWS_FAIL_ON="pre-beta")
    assert res.returncode != 0
    assert res.stdout == ""
    assert "scripts/snapshot-offsite.sh" in res.stderr
    assert NAME in _names(db_env) and len(_names(db_env)) == 2


@pytest.mark.parametrize(
    ("var", "value"),
    [
        ("MINERVA_SNAPSHOT_REMOTE", ""),
        ("MINERVA_SNAPSHOT_AGE_RECIPIENT", ""),
        ("MINERVA_SNAPSHOT_AGE_RECIPIENT", "ssh-ed25519 AAAA"),
    ],
)
def test_bad_settings_fail_before_anything_is_written(db_env, var, value) -> None:
    _live_db(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env={**db_env, var: value}, ok=False)
    assert res.returncode != 0
    assert var in res.stderr and "direnv exec ." in res.stderr
    assert not (Path(db_env["MINERVA_DATA_DIR"]) / "snapshots").exists()


def test_only_snapshots_with_a_marker_are_deleted(db_env) -> None:
    _live_db(db_env)
    for name in (NAME, "20260102T000000Z-pre-unpushed"):
        _snapshot(db_env, name)
    mark_uploaded(db_env, NAME)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert NAME not in _names(db_env)
    assert "20260102T000000Z-pre-unpushed" in _names(db_env)
    assert "snapshot-offsite.sh" in res.stderr and "pre-unpushed" in res.stderr


def test_a_marker_lookalike_does_not_allow_deletion(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    _remote(db_env).mkdir(parents=True)
    (_remote(db_env) / "OFFSITE.txt.bak").write_text("stale")
    _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert NAME in _names(db_env)


def test_an_interrupted_snapshot_is_called_incomplete(db_env) -> None:
    _live_db(db_env)
    (_snapshot(db_env) / "manifest.txt").unlink()
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env)
    assert NAME in _names(db_env)
    line = next(x for x in res.stderr.splitlines() if NAME in x)
    assert "incomplete" in line and "snapshot-offsite.sh" not in line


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


def test_local_only_neither_pushes_nor_deletes(db_env) -> None:
    _live_db(db_env)
    _snapshot(db_env)
    mark_uploaded(db_env, NAME)
    _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_LOCAL_ONLY="1")
    assert len(_names(db_env)) == 2
    assert _calls(db_env) == []
```

Add `test_a_missing_tool_fails_before_anything_is_written`: a PATH holding only symlinks to the system tools the script needs, without `aws`. It exits non-zero, names `aws`, and writes no snapshot.

- [ ] **Step 3: Remove or rework the tests of the old behaviour.** Delete the whole #966 and #969 sections, `test_rotation_without_a_remote_prunes_as_before`, `test_rotation_keeps_the_local_copy_when_the_push_fails` and `test_rotation_pushes_a_snapshot_off_site_before_pruning_it`. Change `test_rotation_keeps_the_local_copy_when_the_remote_cannot_be_listed` to `ok=False`: `snapshot-offsite.sh` lists before uploading, so that run now fails. Change `test_dry_run_says_it_would_push_first` to assert that the new snapshot would be pushed.

- [ ] **Step 4:** Run `.venv/bin/python -m pytest tests/test_snapshot_offsite.py tests/test_snapshot_rotation.py tests/test_snapshot_satellite_dbs.py -q`. Expected: the new tests fail; the satellite tests pass.

- [ ] **Step 5: Implement in `snapshot-db.sh`**, in this order:
  1. The dry run keeps its place, before any check. It names missing settings instead of failing, says the new snapshot would be pushed, lists deletion candidates, and makes no AWS calls.
  2. `require_offsite_settings`: remote set, recipient set and `age1*`, and `aws`, `zstd`, `age` on PATH. Skipped when `MINERVA_SNAPSHOT_LOCAL_ONLY` is non-empty. Runs before `mkdir`.
  3. Take the snapshot, unchanged. `manifest.txt` is still written last, so its absence means an interrupted run.
  4. Local-only: say that it was not pushed, print the path, exit 0.
  5. `MINERVA_SNAPSHOT_QUIET=1 scripts/snapshot-offsite.sh "$snapshot_dir" >&2`. On failure print the kept path and the retry command to stderr, and exit 1.
  6. List the bucket once into `offsite_listing`. On failure, warn and skip deletion.
  7. For each snapshot beyond the keep count, oldest first: with a marker, name it and delete it; without `manifest.txt`, name it as incomplete; otherwise name it with its push command. Match the marker by the exact key `<prefix>/<name>/OFFSITE.txt`, where the prefix is the remote without `s3://<bucket>/` and without a trailing slash.
  8. Remove `warn_if_offsite_stale`, `offsite_record` and `MINERVA_SNAPSHOT_STALE_DAYS`. Rewrite the header's rotation and off-site paragraphs to describe the new order.

- [ ] **Step 6:** Re-run Step 4's command. Expected: all pass. Then `make check`.
- [ ] **Step 7:** Commit: `feat(snapshots): push each snapshot to S3 when it is taken`.

### Task 3: Report the cost

**Files:** Modify `scripts/snapshot-db.sh`; Test `tests/test_snapshot_offsite.py`

**Interfaces:** Consumes: `offsite_listing` from Task 2.

- [ ] **Step 1: Write the failing tests**

```python
def _big_remote_file(env, name: str, gib: int) -> None:
    """Sparse, so it costs no disk. The fake reports st_size."""
    d = _remote(env, name)
    d.mkdir(parents=True, exist_ok=True)
    with (d / "index.sqlite.zst.age").open("wb") as f:
        f.truncate(gib * 2**30)


def test_a_run_reports_count_size_and_cost(db_env) -> None:
    _live_db(db_env)
    _big_remote_file(db_env, NAME, 100)
    mark_uploaded(db_env, NAME)
    _big_remote_file(db_env, "20260102T000000Z-pre-partial", 100)  # no marker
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


def test_a_bad_threshold_falls_back_to_five(db_env) -> None:
    _live_db(db_env)
    res = _run(SNAPSHOT_DB, "pre-beta", env=db_env, MINERVA_SNAPSHOT_COST_WARN="lots")
    assert "MINERVA_SNAPSHOT_COST_WARN='lots'" in res.stderr and "using 5" in res.stderr
```

- [ ] **Step 2:** Run with `-k "cost or threshold"`. Expected: FAIL, no `off-site:` line.
- [ ] **Step 3:** Implement `report_offsite_cost`, called after deletion and only when the listing succeeded. One `awk` pass over `offsite_listing`: count keys ending `/OFFSITE.txt`, sum every size. Accept thresholds matching `^[0-9]+(\.[0-9]+)?$`.
- [ ] **Step 4:** Run `.venv/bin/python -m pytest tests/test_snapshot_offsite.py -q`, then `make check`. Expected: pass.
- [ ] **Step 5:** Commit: `feat(snapshots): report the size and cost of the off-site copies`.

### Task 4: Docs, and the Minerva PR

- [ ] **Step 1: Update the docs.**
  - `docs/MEMORY.md`: rewrite the rotation, *Off-site copies*, *Staleness* and *Switched off by accident* paragraphs. State the `&&` rule with an example, `direnv exec . scripts/snapshot-db.sh <reason> && <command>`, plus local-only mode, `KEEP`, and what to do when a cost alert arrives.
  - `CLAUDE.md`, *Destructive operations*: use the same command form, and say that a non-zero exit means the change must not run.
  - `.envrc.example`: snapshots are pushed when taken; the recipient is required; replace `STALE_DAYS` with `COST_WARN`.
  - `docs/snapshot-offsite-backup-plan.md`: mark push-on-prune and the three-year expiry as replaced, linking the spec.
  - `docs/SCRIPTS.md`: match the new script headers.
- [ ] **Step 2:** Run `git grep -nE 'STALE_DAYS|offsite-remote|keeps the 5' -- . ':!docs/superpowers' ':!docs/backlog-closeout-plan.md'`. Expected: no output. Then `make check`.
- [ ] **Step 3:** Commit, push, open the PR and check its issue link.

### Task 5: Infrastructure PR (`kylereaves.infrastructure`)

Work in a new worktree cut from `origin/main`. The main checkout is on another branch. No local `terraform apply`.

- [ ] **Step 1: Operator step.** Ask the operator which address should receive the alert. They add it as the repository secret `BUDGET_ALERT_EMAIL`.
- [ ] **Step 2: Lifecycle.** In `environments/minerva-backups/main.tf`, remove the `expiration` block from rule `snapshot-retention`. Remove `retention_days` from `variables.tf`. Keep the transition, the noncurrent-version rule, and the other two rules. Correct the comments that call expiry the only deletion path.
- [ ] **Step 3: Budget.** Add `variable "budget_alert_email"` (`string`, `sensitive = true`, no default) and `aws_budgets_budget.s3`: type `COST`, limit `5` `USD`, `MONTHLY`, filtered to service `Amazon Simple Storage Service`. Two email notifications, both `GREATER_THAN` 100 `PERCENTAGE`: one `ACTUAL`, one `FORECASTED`.
- [ ] **Step 4: CI.** Set `TF_VAR_budget_alert_email: ${{ secrets.BUDGET_ALERT_EMAIL }}` wherever a workflow plans this root: `terraform-plan.yml`, `terraform-apply-plan.yml`, `terraform-drift.yml`. Read `terraform-apply-root.yml` and add it there only if it re-plans instead of applying a saved plan. The apply role has `AdministratorAccess`. If the plan role's `ReadOnlyAccess` cannot read budgets, the plan run will say so.
- [ ] **Step 5:** Update the README's *Retention* bullet and add one for the budget.
- [ ] **Step 6:** Run `terraform fmt -check -recursive` and, in the root, `terraform init -backend=false && terraform validate`. Expected: both clean.
- [ ] **Step 7:** Open the PR. Expected plan: 1 to add (budget), 1 to change (lifecycle), 0 to destroy. The operator merges and applies.
- [ ] **Step 8: After the apply,** confirm with the `personal` profile: `get-bucket-lifecycle-configuration` shows no `Expiration.Days` on `snapshot-retention`, and `aws budgets describe-budgets` lists the budget.

### Task 6: Prove it on the real database, then clear the disk

After Task 4 is merged. Every deletion here needs the operator's yes at the time.

- [ ] **Step 1:** Check that no other session is snapshotting, then run `direnv exec . scripts/snapshot-db.sh push-first-check` from the main checkout. Expected: exit 0, a cost line, and `s3 ls` showing the marker. Older local snapshots without a marker are named and kept.
- [ ] **Step 2:** Restore it with the operator approving 1Password: `op document get minerva-age --account my.1password.com --vault Private | direnv exec . scripts/snapshot-restore.sh <name> <empty dir>`. Expected: every checksum matches and `quick_check` says `ok`. Needs about 15 GB free.
- [ ] **Step 3:** Push each local snapshot still missing from S3, then list them for the operator and delete on their yes, along with the restored copy.
- [ ] **Step 4:** Push the two `data/snapshots-archive/` baselines. Show the operator their S3 listings, and delete the local ones only on their yes.
- [ ] **Step 5:** Remove the leftover `data/snapshots/.offsite-remote`. Update the agent memory notes `snapshot_before_destructive_ops.md` and `offsite_snapshot_age_key.md`.

Worktrees cut before the merge still carry the old script, which keeps five local copies and pushes late. They need a rebase before their next snapshot.
