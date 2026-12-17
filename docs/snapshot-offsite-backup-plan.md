# Off-site snapshot backups — plan

Status: **proposed, not implemented** (2026-12-17). Tracked in #962.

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
free on every provider listed.

## Hypothesis

### Provider: any S3-compatible store, chosen by config; start on AWS S3

On throughput, the providers can't be told apart from this desk: a 215 Mbps
uplink saturates long before any of them would. "Most performant" therefore
comes down to the latency to the nearest region and how well multipart
uploads parallelize. Both are measurable, and the measurement is step 1
below rather than a guess here.

On cost, every option is under $2/month at any plausible retention. Pick on
operational fit, not price:

- **S3**: `aws` CLI 2.32 is already installed, and a `personal` profile
  exists. **Use only that profile.** The other profiles on this machine are
  work accounts, and backups of a personal project must not land in them.
  Lifecycle rules can expire old snapshots server-side, and Glacier IR is
  one rule away if retention grows.
- **R2 / B2**: cheaper, with free egress, and reachable from the same
  `aws s3` CLI via `--endpoint-url`. The cost is a new account and
  credentials to manage.

**Recommendation:** write the scripts against the S3 API with
`--endpoint-url` / `--profile` as config, and start on AWS S3 with the
`personal` profile, because nothing new needs to be set up. Revisit if step
1's benchmark shows a large gap.

### Design

1. **Benchmark (one-off, ~10 min).** Upload and download one 3.6 GB
   compressed snapshot to S3 `us-east-1` (and to R2/B2 if accounts exist).
   Record wall time for each. Keep the provider whose times are within 10%
   of line rate; if more than one qualifies, keep the cheapest.
2. **Bucket.** Private, Block Public Access on, versioning off (snapshots
   are immutable and uniquely named), SSE-S3 default encryption. A
   lifecycle rule expires `snapshots/` objects after *N* days. The
   lifecycle rule is the off-site retention policy, so no script ever
   deletes remotely.
3. **Encryption at rest beyond SSE (decide).** `conversations.sqlite` holds
   chat history, which is personal data. If the bucket's provider shouldn't
   be able to read it, pipe it through `age -r <pubkey>` before upload.
   This costs nothing measurable at these sizes.
4. **`scripts/snapshot-offsite.sh <snapshot-dir>`.** For each file in the
   snapshot: `zstd -T0 --long=27 -3` → `<name>.zst`, then write a
   `SHA256SUMS` of the *uncompressed* files and upload the directory to
   `s3://<bucket>/snapshots/<snapshot-name>/` using
   `aws s3 cp --recursive --profile … [--endpoint-url …]`. Compress
   straight into the upload with `zstd -c | aws s3 cp - s3://…` to avoid a
   3.6 GB temp file. In that case pass `--expected-size`, so the CLI picks
   valid multipart part sizes.
5. **Hook into rotation.** In `snapshot-db.sh`, before a snapshot is
   pruned, push it off-site if `MINERVA_SNAPSHOT_REMOTE` is set, and skip
   the local `rm -rf` if the push fails. A failed upload must not cost
   the only copy. When the variable is unset, behaviour is unchanged.
6. **`scripts/snapshot-restore.sh <snapshot-name> [dest]`.** Download,
   `zstd -d --long=27`, verify `SHA256SUMS`, and write to
   `data/snapshots/<name>/`. Run `PRAGMA integrity_check` on
   `index.sqlite` before reporting success. The script never overwrites
   `data/index.sqlite`. Promoting the restored copy stays a manual,
   documented step.
7. **`--long=27` is mandatory on both sides.** A decompressor without
   the matching window flag refuses the file. The restore script owns
   this, and the manifest records the zstd version and flags.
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
  snapshot. An alternative is to push only those with `KEEP`, or only on an
  explicit flag. Pushing on prune is the default because it is the
  behaviour that never silently loses history.
- **The baseline archives** (`data/snapshots-archive/`, 15 GB) are a natural
  first upload once the script exists. After that they could leave local
  disk.
