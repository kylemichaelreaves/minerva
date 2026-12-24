# Snapshots go to S3 first — design

Status: **approved** (2026-12-23). Tracked in #1080.
Replaces the push-on-prune rule in
[snapshot-offsite-backup-plan.md](../../snapshot-offsite-backup-plan.md)
(design step 5) and that plan's three-year expiry.

## Why

`scripts/snapshot-db.sh` uploads a snapshot only when rotation is about to
delete it. The five newest snapshots therefore exist only on one laptop, and
they are the ones that matter most. Those copies also fill the disk: 72 GB of
local backups against 43 GB free on 2026-12-23.

No record was found of the live DB being rolled back to a snapshot. Snapshots
have been used to compare a run before and after, or to replay it on a clone,
usually with the one just taken. One local copy covers that.

## Goals

- A database change starts only after its snapshot is in S3.
- The laptop keeps one snapshot, not five.
- S3 keeps every snapshot, with no expiry.
- The laptop's AWS key still cannot delete anything.
- The storage bill cannot grow unnoticed.

Not goals: continuous replication, deduplication, pruning in S3, or changing
the `.bak.pre-index` file that `minerva index` writes. That file is working
state for the re-index, not a backup.

## Decided by the operator

- Push every snapshot when it is taken.
- Do not keep several copies on the laptop.
- No expiry and no count limit in S3.
- No large bill from losing track of how many backups there are.

## Approaches

| | Trade-off |
|---|---|
| **Keep everything in S3 (picked)** | No pruning to build, and the layout and restore script stay as they are. The bill grows with every snapshot. |
| Newest 5, plus the last 7 days | Bounded cost, but each snapshot has to become one versioned S3 object, so upload and restore are rewritten. |
| Delete after 30 days | One setting, but a quiet month empties the bucket. |

Cost of the pick, at 3.4 GB per snapshot and the plan's list price of
$0.004/GB-month: about 1.4 cents per snapshot per month. 100 snapshots cost
about $1.40 a month, 2,000 about $27. S3 does not charge for deletes, but
Glacier Instant Retrieval bills each object for at least 90 days. A limit can
be added later without redoing any of this.

## The new `snapshot-db.sh`

1. **Check settings first.** If `MINERVA_SNAPSHOT_REMOTE` or
   `MINERVA_SNAPSHOT_AGE_RECIPIENT` is unset, exit non-zero before writing
   anything, and say to run it under `direnv exec .`. The recipient is
   required because chat history would otherwise go up unencrypted, to a
   bucket this machine cannot delete from.
2. **Take the snapshot**, exactly as now.
3. **Push it** with `scripts/snapshot-offsite.sh`. If that fails, keep the
   local copy, print the retry command, and exit non-zero.
4. **Delete older local snapshots**, only after step 3 succeeds. Each one must
   have its own `OFFSITE.txt` in S3. One without it is kept and named, with
   its push command.
5. **Report what S3 holds** (see *Keeping the cost visible*).
6. **Print the snapshot path** on stdout, as now.

`MINERVA_SNAPSHOT_KEEP` stays and its default goes from 5 to 1. `KEEP` files
still protect a snapshot from deletion.

`MINERVA_SNAPSHOT_LOCAL_ONLY=1` is the deliberate way out, for tests and for
working offline. It skips the push, and also skips all deletion, so it can
never remove a copy that exists nowhere else.

The dry run still writes and deletes nothing and makes no AWS calls. It says
what would be pushed and which snapshots are candidates for deletion.

### Callers

A non-zero exit stops these callers: the `make` targets
(`reindex`, `reingest`, `reingest-only`, `post-ingest`) and
`build_biblical_alignment.py`, which uses `check=True`. By hand, or in an
agent session, the exit code is all there is. `docs/MEMORY.md` will say to
join the commands with `&&`.

### Several sessions at once

Sessions share one `data/snapshots/`, so session B may delete session A's
local copy once A's upload is complete. A can still restore from S3 (~5 min,
including the DB check), or `touch` a `KEEP` file to hold it. B never deletes
a snapshot A is still uploading, because its marker is not there yet.

### What this makes unnecessary

- **The staleness warning (#966)** and `MINERVA_SNAPSHOT_STALE_DAYS`. It
  existed because uploads happened late and copies expired. Now a run either
  uploads or fails, and nothing expires.
- **The dropped-variable warning (#969)** and `data/snapshots/.offsite-remote`.
  A missing variable is now an error.

Both are removed, with their tests.

## Upload and restore

`snapshot-offsite.sh` uploads snapshot files with
`--storage-class GLACIER_IR`, so they never pay the Standard rate. The small
`OFFSITE.txt` marker stays in Standard, because it is read on every restore.
`snapshot-restore.sh` needs no change: Glacier Instant Retrieval downloads
start immediately, at about 10 cents per restore.

## Keeping the cost visible

Nothing expires, so the bill only goes up. Two checks keep that from going
unnoticed, and the second does not depend on this laptop:

1. **Every run prints the total**, from one listing of the bucket:

   ```
   off-site: 13 snapshots, 44 GB, about $0.18/month
   ```

   Past `MINERVA_SNAPSHOT_COST_WARN` (default $5 a month) the line becomes a
   warning. The figure is size times $0.004/GB-month, so it reads low while
   older copies are still in Standard. If the listing fails, the run warns but
   does not fail, because the snapshot is already uploaded.
2. **AWS emails the operator** when the account's S3 spend passes $5 in a
   month, or is forecast to. This is an AWS Budget. On 2026-12-23 the account
   had none (`aws budgets describe-budgets` returned null).

$5 a month is about 370 snapshots. At 2026-12-23's pace of about 6 a day that
takes two months, and each further month at that pace adds about $2.50 to the
monthly bill. So the alert arrives while the bill is still small.

**These are alerts, not a cap.** Nothing is deleted or blocked. When one
arrives, the operator chooses: raise the threshold, or add an age limit to the
lifecycle rule. Deleting copies older than 90 days costs nothing extra.

## Infrastructure (`kylereaves.infrastructure`)

In `environments/minerva-backups`, through that repo's PR and CI apply:

- Remove the `expiration` block from the `snapshot-retention` rule, and the
  `retention_days` variable with its validation.
- Keep the 30-day move to Glacier Instant Retrieval. It covers the copies
  already uploaded to Standard.
- Keep versioning, the 90-day window on overwritten versions, and the cleanup
  of abandoned uploads.
- The $5-a-month S3 budget that emails the operator is created by hand, with the
  command in that repo's README, not in Terraform. In Terraform the address
  would be stored in the saved plans and the state. An SNS topic would hide it,
  but encrypting the topic needs a KMS key at about $1 a month. Created
  2026-12-23.
- Update the comments and the README, which call expiry the only deletion path.

The two changes can land in either order. The first copy would not expire
until December 2029.

## Cost in time and disk

Each snapshot takes about 3 minutes longer. The disk briefly holds two
snapshots plus about 4 GB of temporary files, then one snapshot of about 11 GB.

## Tests

With the existing fake `aws`:

- a snapshot is in S3, marker included, when the script exits 0
- a failed push exits non-zero, keeps the new snapshot, and deletes nothing
- a missing remote or recipient exits non-zero and writes nothing
- an older snapshot with a marker is deleted; one without is kept and named
- `KEEP` still protects, and local-only mode neither pushes nor deletes
- the run reports the snapshot count, size and estimated cost, and warns past
  the threshold; incomplete uploads count toward size but not the count
- a failed listing after a good push warns and still exits 0
- snapshot files are uploaded with the `GLACIER_IR` storage class

Then one real run, followed by a real restore from S3 with the checksum and
DB checks. No encrypted copy in the bucket was confirmed restorable while
writing this. The restore needs the operator to approve 1Password.

## Clearing the existing local copies

After the real run and restore succeed:

1. Push `pre-15d` to `pre-15g`, then delete the local copies. This changes the
   earlier suggestion to delete them without uploading, because S3 now keeps
   everything. Later runs may already have pruned some of them.
2. Push the two baselines in `data/snapshots-archive/` (15 GB). Ask the
   operator before deleting them.

## Docs

Update `docs/MEMORY.md`, `.envrc.example`, `CLAUDE.md`'s "Destructive
operations" section, `docs/SCRIPTS.md`, the script headers, and the status
line of the old plan.

## Calls made here, not by the operator

- The alert threshold is $5 a month, and it alerts rather than caps.
- One local snapshot is kept rather than none.
- Encryption is required, not optional.
- A failed push stops the run.
- The #966 and #969 warnings are removed.
- `pre-15d` to `pre-15g` are uploaded before being deleted.
