#!/usr/bin/env bash
# Snapshot the corpus DB + ingest JSONL before any destructive operation.
#
# Usage:
#   scripts/snapshot-db.sh <short-reason>
#
# Writes to data/snapshots/<timestamp>-<reason>/ a copy of
# data/index.sqlite, the satellite databases, and (if present)
# data/chunks.jsonl. The reason tag is required and goes into the
# directory name so a later `ls data/snapshots/` reads as a log of what
# was about to happen.
#
# Set MINERVA_DATA_DIR to point at a different data/ — used by the tests,
# which must never snapshot the live 8.4G corpus.
#
# The DB is copied via `sqlite3 .backup`, NOT a filesystem cp: the DB
# runs in WAL mode, and a plain copy grabs the main file without the
# -wal sibling — silently dropping every not-yet-checkpointed commit
# (the newest LLM-verified xrefs are exactly what lands there) and
# risking a torn copy if a checkpoint runs mid-cp. .backup takes the
# proper locks and folds the WAL in. It's O(filesize) rather than the
# old clonefile O(metadata) — ~a minute for the ~8G DB — which is the
# price of a snapshot that actually contains the data.
#
# The satellite databases go through the same .backup for the same
# reason. metrics.sqlite joined WAL in #630 and inherited the hazard
# without inheriting the warning — measured, a plain cp of it produced a
# readable database missing 5,000 committed rows (#639). conversations,
# translations and concept_cache are still journal_mode=delete and would
# survive a cp today, but they are copied the same way rather than
# differently: the safe call costs nothing on a <1M file, and a per-file
# rule would have to be re-checked every time one of them changes mode,
# which is the mistake this is fixing.
#
# Rotation policy: keeps the most recent $MINERVA_SNAPSHOT_KEEP
# snapshots (default 2). Older ones are pruned automatically so the
# snapshot directory doesn't grow without bound. At ~11G per snapshot of
# the current DB (measured Dec 2026; it was ~8.8G when this default was 5), 5 had
# grown to 57G on a disk left with 12G free, and the old default of 20
# quietly grew to 128G. Two keeps the latest rollback point plus the one
# before it at ~22G; raise it per run when a longer history is wanted.
#
# Rotation names every directory it removes, with its reason tag, BEFORE
# removing it. It used to print `(pruned 3 older snapshots)` afterwards,
# which is true and tells you nothing about which three — that is what it
# said while destroying three ~8.8G rollback points, one of them the
# baseline an issue comment cited (#653).
#
# To keep one permanently, `touch` a KEEP file inside it:
#
#     touch data/snapshots/20260911T201736Z-before-0035/KEEP
#
# A protected snapshot is never pruned AND does not count against
# $MINERVA_SNAPSHOT_KEEP — otherwise protecting one would silently
# shorten how far back the unprotected history reaches, which is a second
# surprise deletion caused by preventing the first. The corollary is that
# protection is the one way this directory can grow without bound, which
# is the point: you asked for it by name.
#
# MINERVA_SNAPSHOT_DRY_RUN=1 reports what rotation would prune and writes
# nothing at all — no snapshot, no deletions.
#
# Off-site: with MINERVA_SNAPSHOT_REMOTE set (s3://<bucket>/snapshots), each
# snapshot is pushed off-site by scripts/snapshot-offsite.sh BEFORE rotation
# removes it. If the push fails, the local snapshot is kept and named, and
# rotation goes on with the rest. A failed upload must never cost the only
# copy. A snapshot already off-site is skipped quickly. Each push takes ~3 min
# for the ~11 GB index (compress + upload), so a run that prunes waits for it.
# Unset, rotation behaves exactly as before. Restore with
# scripts/snapshot-restore.sh. See docs/snapshot-offsite-backup-plan.md (#962).
#
# Off-site staleness (#966): with MINERVA_SNAPSHOT_REMOTE set, every real run
# ends by listing the remote once and warning when the newest COMPLETE copy
# (its OFFSITE.txt) was uploaded more than MINERVA_SNAPSHOT_STALE_DAYS ago
# (default 90). Uploads happen only when rotation prunes, and the bucket
# expires objects by age alone (1095 days after upload), so a long quiet spell,
# a revoked key or a failing push would otherwise let the last remote copy
# lapse with no signal. The age is the upload time, not the timestamp in the
# snapshot's name: the first copy was taken 2026-10-08 and uploaded 71 days
# later. A listing that fails is reported too. Both are warnings only; the
# snapshot this run took is never at stake. The dry run makes no AWS calls.
#
# Off-site switched off by accident (#969): when that listing finds a complete
# copy, the remote's name is recorded in data/snapshots/.offsite-remote. A later
# run with MINERVA_SNAPSHOT_REMOTE unset would otherwise look exactly like a
# checkout that never had off-site copies; with the record there, it warns.
# Delete the file to stop off-site copies on purpose.
#
# Role: workflow

set -euo pipefail

if [[ $# -lt 1 ]]; then
    echo "usage: $0 <short-reason>" >&2
    echo "  example: $0 pre-llm-verify" >&2
    exit 1
fi

reason="$1"
# Strip any path-unfriendly characters from the reason; keep it as a
# slug so the directory name is shell-safe.
reason_slug=$(printf '%s' "$reason" | tr -c '[:alnum:]._-' '-' | sed 's/--*/-/g; s/^-//; s/-$//')
if [[ -z "$reason_slug" ]]; then
    echo "error: reason '$reason' contains no usable characters" >&2
    exit 1
fi

# Repo-root anchor: the script lives in scripts/, so the repo root is
# its parent. Resolving via dirname keeps the script callable from any
# cwd.
repo_root=$(cd "$(dirname "$0")/.." && pwd)
data_dir="${MINERVA_DATA_DIR:-$repo_root/data}"
snapshot_root="$data_dir/snapshots"

if [[ ! -f "$data_dir/index.sqlite" ]]; then
    echo "error: $data_dir/index.sqlite does not exist; nothing to snapshot" >&2
    exit 1
fi

# Reason tag of a snapshot directory, for the prune report. A name alone
# is a timestamp; the reason is what tells you whether losing it matters.
describe_snapshot() {
    local name="$1" reason=""
    if [[ -f "$snapshot_root/$name/manifest.txt" ]]; then
        reason=$(sed -n 's/^reason: //p' "$snapshot_root/$name/manifest.txt" | head -1)
    fi
    if [[ -n "$reason" ]]; then
        printf '%s  (reason: %s)' "$name" "$reason"
    else
        printf '%s' "$name"
    fi
}

# Split existing snapshots into protected (KEEP marker) and prunable,
# oldest first. Lexical order is chronological — the names are ISO 8601
# in UTC.
protected_snapshots=()
prunable_snapshots=()
if [[ -d "$snapshot_root" ]]; then
    while IFS= read -r snap_name; do
        [[ -n "$snap_name" ]] || continue
        if [[ -e "$snapshot_root/$snap_name/KEEP" ]]; then
            protected_snapshots+=("$snap_name")
        else
            prunable_snapshots+=("$snap_name")
        fi
    done < <(cd "$snapshot_root" 2>/dev/null && ls -1d -- *-* 2>/dev/null | sort)
fi

keep="${MINERVA_SNAPSHOT_KEEP:-2}"
if ! [[ "$keep" =~ ^[0-9]+$ ]] || (( keep < 1 )); then
    echo "warning: MINERVA_SNAPSHOT_KEEP='$keep' is not a positive integer; using 2" >&2
    keep=2
fi

if [[ -n "${MINERVA_SNAPSHOT_DRY_RUN:-}" ]]; then
    # Counts the snapshot this run WOULD have taken, since that is the one
    # whose arrival does the evicting.
    would_have=$(( ${#prunable_snapshots[@]} + 1 ))
    echo "dry run: nothing written." >&2
    echo "  ${#prunable_snapshots[@]} prunable + ${#protected_snapshots[@]} protected snapshot(s); keep=$keep" >&2
    if (( would_have > keep )); then
        overflow_count=$(( would_have - keep ))
        if [[ -n "${MINERVA_SNAPSHOT_REMOTE:-}" ]]; then
            echo "  would push each off-site to $MINERVA_SNAPSHOT_REMOTE first, then prune $overflow_count:" >&2
        else
            echo "  would prune $overflow_count:" >&2
        fi
        for old in "${prunable_snapshots[@]:0:$overflow_count}"; do
            echo "    $(describe_snapshot "$old")" >&2
        done
    else
        echo "  would prune 0" >&2
    fi
    if (( ${#protected_snapshots[@]} > 0 )); then
        echo "  protected, never pruned:" >&2
        for kept in "${protected_snapshots[@]}"; do
            echo "    $(describe_snapshot "$kept")" >&2
        done
    fi
    exit 0
fi

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
snapshot_dir="$snapshot_root/${timestamp}-${reason_slug}"
mkdir -p "$snapshot_dir"

# WAL-safe copy via the backup API (see header). Fallback for hosts
# without the sqlite3 CLI: copy main + -wal + -shm together — only
# consistent if nothing is writing, hence the loud warning.
# Satellites are optional — a fresh checkout has none of them — so the
# list is filtered by existence rather than required.
satellites=(metrics conversations translations concept_cache)

if command -v sqlite3 >/dev/null 2>&1; then
    sqlite3 "$data_dir/index.sqlite" ".backup '$snapshot_dir/index.sqlite'"
    for name in "${satellites[@]}"; do
        if [[ -f "$data_dir/$name.sqlite" ]]; then
            sqlite3 "$data_dir/$name.sqlite" ".backup '$snapshot_dir/$name.sqlite'"
        fi
    done
else
    echo "warning: sqlite3 CLI not found — falling back to file copy of" >&2
    echo "         each database + its WAL siblings. Only consistent if no" >&2
    echo "         process is writing to them right now." >&2
    for stem in index "${satellites[@]}"; do
        for f in "$stem.sqlite" "$stem.sqlite-wal" "$stem.sqlite-shm"; do
            if [[ -f "$data_dir/$f" ]]; then
                cp -p "$data_dir/$f" "$snapshot_dir/$f"
            fi
        done
    done
fi

# chunks.jsonl is the upstream ingest artifact — if it's gone, the
# snapshot is fine without it, but having both lets us reconstruct
# both halves of an ingest+index cycle.
if [[ -f "$data_dir/chunks.jsonl" ]]; then
    if cp -cp "$data_dir/chunks.jsonl" "$snapshot_dir/chunks.jsonl" 2>/dev/null; then
        :
    else
        cp -p "$data_dir/chunks.jsonl" "$snapshot_dir/chunks.jsonl"
    fi
fi

# Drop a tiny manifest. Records the reason + what host produced the
# snapshot + which migration head was applied (cheap; one sqlite call).
{
    echo "reason: $reason"
    echo "reason_slug: $reason_slug"
    echo "timestamp_utc: $timestamp"
    echo "host: $(hostname)"
    echo "cwd: $repo_root"
    if command -v sqlite3 >/dev/null 2>&1; then
        head=$(sqlite3 "$snapshot_dir/index.sqlite" \
            "SELECT MAX(version) FROM schema_migrations" 2>/dev/null || true)
        echo "migration_head: ${head:-unknown}"
        xref=$(sqlite3 "$snapshot_dir/index.sqlite" \
            "SELECT COUNT(*) FROM cross_references" 2>/dev/null || true)
        echo "cross_references_count: ${xref:-unknown}"
        chunks=$(sqlite3 "$snapshot_dir/index.sqlite" \
            "SELECT COUNT(*) FROM chunks" 2>/dev/null || true)
        echo "chunks_count: ${chunks:-unknown}"
    fi
} > "$snapshot_dir/manifest.txt"

# Rotation: keep the N most-recent PRUNABLE snapshots, drop the rest.
# The partition, the keep count and the ordering were all established
# above (the dry-run path needs them before anything is written).
# while-read (not mapfile) so the script also runs under macOS's
# /bin/bash 3.2 if the env-resolved bash is ever the system one.
#
# The snapshot just taken is itself prunable and is not in the array —
# it is counted here, because its arrival is what does the evicting.
prunable_total=$(( ${#prunable_snapshots[@]} + 1 ))
if (( prunable_total > keep )); then
    overflow_count=$(( prunable_total - keep ))
    # Name them BEFORE deleting: this output is the only record that a
    # full rollback point existed.
    echo "pruning $overflow_count older snapshot$( (( overflow_count == 1 )) || echo s ):" >&2
    for old in "${prunable_snapshots[@]:0:$overflow_count}"; do
        echo "  $(describe_snapshot "$old")" >&2
        if [[ -n "${MINERVA_SNAPSHOT_REMOTE:-}" ]]; then
            # QUIET: no transfer bar inside rotation (see snapshot-offsite.sh).
            if ! MINERVA_SNAPSHOT_QUIET=1 "$repo_root/scripts/snapshot-offsite.sh" "$snapshot_root/$old"; then
                echo "  off-site push FAILED for $old; kept locally, not pruned." >&2
                echo "  Retry with: scripts/snapshot-offsite.sh $snapshot_root/$old" >&2
                continue
            fi
        fi
        rm -rf -- "$snapshot_root/$old"
    done
fi

# Off-site staleness and the dropped variable: see the header (#966, #969).
offsite_record="$snapshot_root/.offsite-remote"
warn_if_offsite_stale() {
    local remote="${MINERVA_SNAPSHOT_REMOTE%/}" stale_days="${MINERVA_SNAPSHOT_STALE_DAYS:-90}"
    if ! [[ "$stale_days" =~ ^[0-9]+$ ]] || (( stale_days < 1 )); then
        echo "warning: MINERVA_SNAPSHOT_STALE_DAYS='$stale_days' is not a positive integer; using 90" >&2
        stale_days=90
    fi
    local aws_cmd=(aws)
    if [[ -n "${MINERVA_SNAPSHOT_AWS_PROFILE:-}" ]]; then
        aws_cmd+=(--profile "$MINERVA_SNAPSHOT_AWS_PROFILE")
    fi
    # `s3 ls` exits 1 when nothing matches (an empty remote), and other
    # non-zero codes on real errors; see snapshot-offsite.sh.
    local listing rc=0
    listing=$("${aws_cmd[@]}" s3 ls --recursive "$remote/" 2>/dev/null) || rc=$?
    if (( rc != 0 && rc != 1 )); then
        echo "warning: could not list $remote/ (aws exit $rc). If this persists, off-site" >&2
        echo "         pushes are failing too, and the remote copies are ageing out." >&2
        return 0
    fi
    # Lines are `<date> <time> <size> <key>`; dates sort as text.
    local newest
    newest=$(awk '$4 ~ /\/OFFSITE\.txt$/ { print $1 }' <<<"$listing" | sort | tail -n 1)
    local cutoff
    if [[ -n "$newest" ]]; then
        printf '%s\n' "$remote" > "$offsite_record"
    fi
    cutoff=$(date -v-"${stale_days}"d +%F 2>/dev/null || date -d "$stale_days days ago" +%F)
    if [[ -n "$newest" && ! "$newest" < "$cutoff" ]]; then
        return 0
    fi
    if [[ -z "$newest" ]]; then
        echo "warning: no complete off-site copy under $remote/." >&2
    else
        echo "warning: the newest off-site copy was uploaded $newest, over $stale_days days ago." >&2
        echo "         Remote copies expire 1095 days after upload, and uploads only" >&2
        echo "         happen when rotation prunes." >&2
    fi
    echo "         Push the snapshot just taken: scripts/snapshot-offsite.sh $snapshot_dir" >&2
}
if [[ -n "${MINERVA_SNAPSHOT_REMOTE:-}" ]]; then
    warn_if_offsite_stale
elif [[ -f "$offsite_record" ]]; then
    echo "warning: MINERVA_SNAPSHOT_REMOTE is not set, but this checkout has off-site" >&2
    echo "         copies under $(<"$offsite_record")/. Snapshots are no longer" >&2
    echo "         pushed before rotation deletes them. Restore the variable in .envrc," >&2
    echo "         or delete $offsite_record to turn this off." >&2
fi

echo "$snapshot_dir"
