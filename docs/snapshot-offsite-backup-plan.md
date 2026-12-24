# Off-site snapshot backups — plan

Status: **implemented** (#962), then partly replaced (#1080, 2026-12-23).
[The push-first design](superpowers/specs/2026-12-23-snapshot-push-first-design.md)
replaces push-on-prune (design step 5), the three-year expiry, and the
staleness warning. The measurements, encryption and access design still hold.

## Goal

Keep a longer history of DB snapshots than local disk allows, without
giving up a fast local rollback. Local rotation now keeps 2 snapshots of
~11 GB each (PR #961). Older snapshots should go off-site, compressed, and
come back with one command.

Non-goals: continuous replication (Litestream-style WAL shipping), or backing
up `data/` source corpora. The corpora are re-fetchable; the DB's
derived state (xrefs, LLM verdicts, lemmas, embeddings) is not.

## Measured

All of the measurements below come from one snapshot,
`20261008T213038Z-pre-reingest-only`, on a 12-core M-series Mac.

**Compression (`zstd -T0 --long=27`):**

| file | raw | level | compressed | ratio | time |
|---|---|---|---|---|---|
| `index.sqlite` | 11,798,118,400 | 3 | 3,594,170,633 | 3.28× | 9 s |
| `index.sqlite` | " | 9 | 3,294,697,572 | 3.58× | 19 s |
| `index.sqlite` | " | 15 | 3,195,911,537 | 3.69× | 89 s |
| `chunks.jsonl` | 337,163,811 | 3 | 69,292,838 | 4.87× | <1 s |

Decompressing the level-3 file takes **8 s**. The decompressed output is
byte-identical to the original (`zstd -dc … | cmp - index.sqlite` →
identical). The satellite DBs total under 3 MB and don't matter for these
numbers.

**Link (`networkQuality -s`):** 215 Mbps up, 600 Mbps down.

Together, these numbers mean one full compressed snapshot (~3.66 GB) uploads
in **~2.3 min** and downloads in **~50 s** at line rate, compared with
~9 s to compress and ~8 s to decompress. Neither the compressor nor the
choice of provider is the bottleneck; the link is.

Going above level 3 doesn't pay off: level 9 saves 300 MB (~11 s of upload)
for 10 s more CPU, and level 15 saves 400 MB for 80 s more CPU.

**Prices** (list prices as of 2026-12, US regions; check before relying on
them):

| provider | storage $/GB-mo | egress | free tier | notes |
|---|---|---|---|---|
| AWS S3 Standard | 0.023 | $0.09/GB beyond 100 GB/mo free | — | |
| AWS S3 Glacier Instant Retrieval | 0.004 | + ~$0.03/GB retrieval | — | 90-day minimum |
| Cloudflare R2 Standard | 0.015 (→ 0.0185 Jan 2027) | free | 10 GB | |
| Backblaze B2 | ~0.00695 | free up to 3× stored | 10 GB | |

Monthly cost at ~3.66 GB per snapshot:

| retained off-site | size | S3 Std | S3 Glacier IR | R2 | B2 |
|---|---|---|---|---|---|
| 5 | 18 GB | $0.42 | $0.07 | $0.12 | $0.06 |
| 10 | 37 GB | $0.84 | $0.15 | $0.40 | $0.19 |
| 20 | 73 GB | $1.68 | $0.29 | $0.95 | $0.44 |

**Correction to the earlier estimate given in chat:** a restore does *not*
cost about $1 in S3 egress. The figure was calculated on the uncompressed
11 GB at $0.09/GB, but a compressed restore is 3.6 GB, and AWS's 100 GB/month
free transfer-out covers it entirely. At this scale, egress is effectively
free on every provider listed. **Retrieval is not free on Glacier IR:** at
~$0.03/GB, restoring a 3.6 GB snapshot costs about $0.11. The bucket moves
snapshots to Glacier IR after 30 days, so most restores pay it.

**First backup, timed against the real bucket (2026-12-18).** I uploaded
`20261008T213038Z-pre-reingest-only` to
`s3://minerva-snapshots-756678551734/snapshots/<name>/` as the IAM user
`minerva-snapshot-backup` (through its CLI profile, `minerva-backup`). It holds one `<file>.zst` per snapshot file, a
`SHA256SUMS` over the uncompressed files, and an `OFFSITE.txt` with the
zstd version and flags. `-shm`/`-wal` are excluded: the WAL is 0 bytes,
and `.backup` output is self-contained.

| step | time | notes |
|---|---|---|
| compress all files (`-T0 --long=27 -3`) | 9 s | 3,663,391,010 bytes total |
| `shasum -a 256` of the uncompressed files | 22 s | |
| upload (`aws s3 cp --recursive`, CLI defaults) | **174 s** | ≈168 Mbps, 78% of the measured 215 Mbps uplink |
| download (same) | **114 s** | ≈257 Mbps, 43% of the measured 600 Mbps |
| decompress + verify every checksum (streamed) | 26 s | 7/7 files byte-identical |
| `PRAGMA quick_check` on `index.sqlite` | **154 s** | read-only, on the local copy; `ok` |

A full restore is therefore about **2.5 min without a DB check and ~5 min
with `quick_check`**. The earlier estimate of "roughly a minute" was wrong
on the download: S3 delivered 43% of line rate, not ~100%. The integrity
check is the slowest step, as expected. `integrity_check`, which is
stricter, is slower still and wasn't timed.

## Hypothesis

### Provider: AWS S3, in the kylereaves.infrastructure account (decided 2026-12-18)

On throughput, the providers can't be told apart from this desk: a 215 Mbps
uplink saturates long before any of them would. On cost, every option is
under $2/month. S3 wins on operational fit: the account, the Terraform repo
that manages it, and the CLI already exist. R2 and B2 would each be a new
account to run for a saving of cents.

The scripts still take `--profile` / `--endpoint-url` as config, so moving
providers later is a settings change rather than a rewrite.

**Restore time:** measured in the table above (~2.5 min, ~5 min with
`quick_check`). It replaces an earlier estimate of about a minute.

### Infrastructure: a new root in `kylereaves.infrastructure`

The account is `756678551734` (`us-east-1`), managed from
`~/src/kylereaves.infrastructure`. The local `personal` profile logs into
that account **as root**. Neither the backup scripts nor anything else
should run as root, and root cannot call `sts:AssumeRole`, so the scripts
need an identity of their own.

Changes reach AWS through that repo's CI: merge to `main`, an automatic
plan run, then a manual apply. Follow it; don't apply locally.

1. **New root `environments/minerva-backups/`** with its own state key
   (`minerva-backups/terraform.tfstate` in
   `kyle-terraform-state-756678551734`, `use_lockfile = true`), copying
   the `backend.tf` shape of `environments/demos-prod`. It reads no
   `terraform_remote_state`, so it is **tier 1**.
2. **Register the root in all four CI lists.** These are the
   `terraform-plan.yml` matrix, the `terraform-drift.yml` matrix, the root
   list in `terraform-apply-plan.yml`, and the `t1` array in
   `terraform-apply.yml`. `terraform-apply.yml` fails a run that contains
   a root it cannot tier, so missing that one blocks every apply after the
   merge. Add the root to the README's structure tree too.
3. **Bucket `minerva-snapshots-756678551734`.** Use the account-suffixed
   naming of the state bucket, with the same baseline as `modules/backend`:
   - Block Public Access (all four flags).
   - SSE-S3 (`AES256`) default encryption.
   - A `DenyInsecureTransport` bucket policy.
   - Versioning **on**, with noncurrent versions kept 90 days. An
     earlier draft turned it off, reasoning that keys are never reused.
     That missed that the backup user's own `PutObject` + `ListBucket`
     let a leaked key overwrite every snapshot, so "no delete permission"
     would not have protected the history (raised by SonarCloud's review
     on kylereaves.infrastructure PR 80). In normal use nothing becomes
     noncurrent, so it costs nothing. A second rule removes expired
     delete markers, and the data is gone *N* + 90 days after upload.
     Server access logs go to a dedicated log bucket in the same root.
   - A lifecycle rule on `snapshots/` that moves objects to
     `GLACIER_IR` after 30 days and expires them after *N* days (default
     1095, i.e. three years; a variable). It also aborts incomplete
     multipart uploads after 7 days, so an interrupted 3.6 GB upload
     doesn't keep billing.
   - The lifecycle rule is the only remote deletion. No script deletes
     from the bucket. S3 runs the rule itself, not as an IAM principal,
     so no identity needs `s3:DeleteObject`.
   - **Expiry is by age, not count.** If no snapshot is uploaded for
     *N* days, every snapshot expires and the bucket is empty. Three
     years makes that unlikely (decided 2026-12-18). Keeping the newest
     *N* instead would need a separate pruner identity with delete
     rights; that was rejected for now.
   - **Nothing alerted if uploads stopped.** An expired key or a dropped
     `.envrc` variable left only a warning in one terminal. The
     compensating control is now in `snapshot-db.sh` (#966): every real run
     checks the upload time of the newest remote `OFFSITE.txt` and warns
     past 90 days, or when the listing fails. A dropped
     `MINERVA_SNAPSHOT_REMOTE` leaves it no bucket to ask, so a run that finds
     a complete copy records the remote in `data/snapshots/.offsite-remote`,
     and later runs without the variable warn (#969).
4. **Writer identity: IAM user `minerva-snapshot-backup`.** Give it an
   inline policy allowing `s3:PutObject`, `s3:GetObject` and
   `s3:AbortMultipartUpload` on `…/snapshots/*`, plus `s3:ListBucket`
   on the bucket (prefix-conditioned to `snapshots/`). Nothing else.
   - `aws s3 cp` needs nothing more for a multipart upload: the 3.59 GB
     `index.sqlite.zst` uploaded in parts under exactly this policy. The
     user can't list or resume an interrupted multipart upload
     (`s3:ListMultipartUploadParts`, `s3:ListBucketMultipartUploads`). It
     doesn't need to: a retry starts a fresh upload, and the lifecycle rule
     aborts the leftover parts after 7 days.
   - It gets no `s3:DeleteObject`. That way a compromised laptop
     credential can't wipe the history, which is the point of an
     off-site copy. `PutObject` can still overwrite, which is why
     versioning is on. The user has neither `s3:DeleteObjectVersion` nor
     `s3:PutBucketVersioning`, and the bucket policy's read deny covers
     `s3:GetObjectVersion` too.
   - **Create the access key by hand, not in Terraform**
     (`aws iam create-access-key` from the `personal` profile). An
     `aws_iam_access_key` resource writes the secret into state.
   - Store the key as a `[minerva-backup]` profile in
     `~/.aws/credentials` on the laptop. Minerva's `.envrc` sets
     `MINERVA_SNAPSHOT_AWS_PROFILE=minerva-backup` and
     `MINERVA_SNAPSHOT_REMOTE=s3://minerva-snapshots-756678551734/snapshots`.
     Add the two names to `.envrc.example`.
5. **Keep CI's read-only role out of the objects.** The plan and drift
   role (`github_actions_plan`) has the AWS-managed `ReadOnlyAccess`
   policy, which includes `s3:GetObject` on **every** bucket in the
   account. Without a guard, any workflow run in the infrastructure repo
   could read the backups, including `conversations.sqlite`. Add a
   bucket-policy statement that denies `s3:GetObject` on `snapshots/*` to
   every principal except the backup user. The plan role still needs
   bucket-level reads (`GetBucket*`, `ListBucket`) to plan the root, so
   deny only object reads. Check that a plan run still succeeds after
   adding it.
   - **Break-glass.** The deny binds the root user too, so the backup user
     is the only identity that can read a snapshot. If its key or the
     laptop is lost, use the `personal` (root) profile to create a new
     access key for `minerva-snapshot-backup`. That's an IAM action, which
     the bucket policy doesn't govern. If the user itself is gone, root can
     still delete or edit the bucket policy: AWS documents that a policy
     denying everyone can be removed with root credentials (and not by
     AWS Support). Then put the deny back through Terraform.
6. **Outputs:** the bucket name and ARN, and the user ARN. Minerva doesn't
   read them; they're for the README and drift checks.

### Design

1. **Benchmark: done 2026-12-18** (see *Measured*), as a real first
   backup rather than a throwaway file. The backup user can't delete, so a
   test file would have lived for the full retention. Download reached 43%
   of line rate. Raising `s3.max_concurrent_requests` (default 10) /
   `multipart_chunksize` was the obvious lever. **Measured 2026-12-18 and
   not adopted (#964):** four interleaved downloads of the same 3.66 GB
   copy gave 193 and 192 Mbps at defaults, and 213 and 200 Mbps at
   32 requests / 64 MB parts, about +6% against a 600 Mbps line.
   Concurrency is not what holds the download back, and that run's own
   default speed was 25% below the first one, so the path varies more
   than the setting moves it. The restore script should default to `quick_check`
   (154 s), with full `integrity_check` behind a flag.
2. **Bucket:** defined in kylereaves.infrastructure, as above.
3. **Encryption at rest beyond SSE (decide).** `conversations.sqlite` holds
   chat history, which is personal data. If the bucket's provider shouldn't
   be able to read it, pipe it through `age -r <pubkey>` before upload.
   This costs nothing measurable at these sizes. **Decided 2026-12-18
   (#964): age, with the private key in the operator's password manager.**
   It is a stage after `zstd` in step 4 (`MINERVA_SNAPSHOT_AGE_RECIPIENT`)
   and before `zstd -d` in step 6. The restore reads the key from a pipe or
   a hidden prompt and checks it against the recipient recorded in
   `OFFSITE.txt` before downloading. The copy uploaded on 2026-12-18
   predates this and stays plaintext.
4. **`scripts/snapshot-offsite.sh <snapshot-dir>`.** For each file in the
   snapshot: `zstd -T0 --long=27 -3` → `<name>.zst`, then write a
   `SHA256SUMS` of the *uncompressed* files and upload the directory to
   `s3://<bucket>/snapshots/<snapshot-name>/` using
   `aws s3 cp --recursive --profile …`. Write an `OFFSITE.txt` manifest
   (snapshot name, zstd version, flags, upload time) and upload it
   **last**: its presence marks the copy complete, so an interrupted
   upload never looks restorable.
   - **Never re-push over a complete copy.** If `OFFSITE.txt` already
     exists under the prefix (matched by exact name, not by `s3 ls`'s
     prefix match), skip the snapshot and exit 0. Otherwise a re-push
     would overwrite the `.zst` objects under an old marker and old
     `SHA256SUMS`, and a half-overwritten copy would look complete. A retry
     after a *failed* push is safe: that push never wrote the marker.
   - **Built as staged files, not streamed.** The files are compressed
     into a temp directory (~3.7 GB) and uploaded from there. Streaming
     (`zstd -c | aws s3 cp - …`, with `--expected-size`) would save the
     temp space but lose the per-file retry. Revisit only if `$TMPDIR`
     space becomes a problem (#964).
5. **Hook into rotation.** In `snapshot-db.sh`, before a snapshot is
   pruned, push it off-site if `MINERVA_SNAPSHOT_REMOTE` is set, and skip
   the local `rm -rf` if the push fails. A failed upload must not cost
   the only copy. When the variable is unset, behaviour is unchanged.
6. **`scripts/snapshot-restore.sh <snapshot-name> [dest]`.** Download,
   `zstd -d --long=27`, verify `SHA256SUMS`, and write to
   `data/snapshots/<name>/`. Refuse a copy without `OFFSITE.txt`, and any
   file `SHA256SUMS` doesn't list. Run `PRAGMA quick_check` on
   `index.sqlite` before reporting success (154 s), with `integrity_check`
   behind `--full-check`. The script never overwrites
   `data/index.sqlite`. Promoting the restored copy stays a manual,
   documented step.
7. **`--long=27` on the decompress side is for clarity, not required.**
   zstd's default decompression window limit is 2^27 (128 MB), so a
   `--long=27` file decompresses with plain `zstd -d`. Measured with zstd
   1.6.0 on 600 MB of data: `--long=27` decompressed without the flag and
   was byte-identical; `--long=28` was refused ("Window size larger than
   maximum"). Going above 27 would make the flag mandatory. `OFFSITE.txt`
   records the zstd version and flags either way.
8. **Tests.** Run against a local S3 stand-in (`moto` server, or MinIO if
   it's already around), with a tiny fixture DB. Round-trip
   compress → upload → download → verify. Also check the hook: a failed
   upload leaves the local snapshot in place.
9. **Docs.** Add a section to `docs/MEMORY.md` next to the rotation
   paragraph covering what goes off-site, how to restore, and where
   credentials live (`.envrc`, never committed; add the variable names to
   `.envrc.example`).

### Risks / open questions

- **Dedup.** Consecutive snapshots taken around the same operation are
  nearly identical (the two `pre-reingest-only` snapshots were 27 s apart).
  A chunk-deduplicating tool such as restic could store far less than
  3.6 GB per snapshot. That's untested; SQLite page churn after a re-index
  may defeat it. Measure it before adopting restic, which would replace
  steps 4–6 rather than add to them.
- **Which snapshots go off-site.** Pushing on prune (step 5) sends every
  snapshot that rotation *prunes*. `KEEP`-protected snapshots are never
  pruned, so the hook never sees them, and those are often the ones that
  matter most (the baselines cited in `docs/MEMORY.md`). They need a
  manual push, `scripts/snapshot-offsite.sh data/snapshots/<name>`, which
  `docs/MEMORY.md` documents. Pushing on prune is still the default,
  because it is the behaviour that never silently loses history.
- **The baseline archives** (`data/snapshots-archive/`, 15 GB) are a natural
  first upload once the script exists. After that they could leave local
  disk.
