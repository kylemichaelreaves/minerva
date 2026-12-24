#!/usr/bin/env bash
# Snapshot the corpus DB + ingest JSONL before any destructive operation, and
# push the snapshot to S3.
#
# Usage:
#   direnv exec . scripts/snapshot-db.sh <short-reason> && <the operation>
#
# The `&&` matters: a non-zero exit means the snapshot is not safely in S3, so
# the operation must not run.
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
# Order of work (#1080):
#   1. Check the settings and tools, before the copy, which takes a minute.
#   2. Take the snapshot. manifest.txt is written last, so a directory without
#      one is an interrupted copy.
#   3. Push it with scripts/snapshot-offsite.sh (~3 min for the ~11 GB index).
#      If that fails, keep the local copy, say how to retry, and exit 1.
#   4. Delete older local snapshots, but only those whose completion marker
#      (OFFSITE.txt) is in S3. Any other one is kept and named.
#   5. Report how many snapshots S3 holds and what they cost a month.
# S3 keeps every snapshot; nothing there expires. Restore one with
# scripts/snapshot-restore.sh. Design:
# docs/superpowers/specs/2026-12-23-snapshot-push-first-design.md.
#
# Settings (in .envrc; see .envrc.example):
#   MINERVA_SNAPSHOT_REMOTE         s3://<bucket>/snapshots  (required)
#   MINERVA_SNAPSHOT_AGE_RECIPIENT  age public key           (required: a
#                                   snapshot holds chat history, and this
#                                   machine cannot delete from the bucket)
#   MINERVA_SNAPSHOT_AWS_PROFILE    AWS CLI profile          (optional)
#   MINERVA_SNAPSHOT_KEEP           local snapshots to keep  (default 1)
#   MINERVA_SNAPSHOT_COST_WARN      warn when the copies in S3 cost more than
#                                   this many dollars a month (default 5)
#   MINERVA_SNAPSHOT_LOCAL_ONLY=1   work offline: no push, and no deletion
#                                   either, so it can never remove a copy that
#                                   exists nowhere else
#   MINERVA_SNAPSHOT_DRY_RUN=1      report what a run would push and prune;
#                                   writes nothing and makes no AWS calls
#
# Rotation names every directory it removes, with its reason tag, BEFORE
# removing it. It once printed only `(pruned 3 older snapshots)` while
# destroying three rollback points, one of them a baseline an issue comment
# cited (#653).
#
# To hold one on this machine, `touch` a KEEP file inside it:
#
#     touch data/snapshots/20260911T201736Z-before-0035/KEEP
#
# It is then never pruned and does not count against $MINERVA_SNAPSHOT_KEEP.
# Several sessions share this directory, so this is also how to stop another
# session's run from pruning the copy you are comparing against.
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
        # Another run may prune the directory between the check and the read.
        reason=$(sed -n 's/^reason: //p' "$snapshot_root/$name/manifest.txt" 2>/dev/null | head -1) || true
    fi
    if [[ -n "$reason" ]]; then
        printf '%s  (reason: %s)' "$name" "$reason"
    else
        printf '%s' "$name"
    fi
}

# Split the snapshots older than $1 (a directory name) into protected (KEEP
# marker) and prunable, oldest first. Lexical order is chronological: the names
# are ISO 8601 in UTC. A snapshot newer than $1 is another session's and is not
# ours to judge.
scan_older_snapshots() {
    local than="$1" snap_name
    protected_snapshots=()
    prunable_snapshots=()
    [[ -d "$snapshot_root" ]] || return 0
    while IFS= read -r snap_name; do
        [[ -n "$snap_name" && "$snap_name" < "$than" ]] || continue
        if [[ -e "$snapshot_root/$snap_name/KEEP" ]]; then
            protected_snapshots+=("$snap_name")
        else
            prunable_snapshots+=("$snap_name")
        fi
    done < <(cd "$snapshot_root" 2>/dev/null && ls -1d -- *-* 2>/dev/null | sort)
}

keep="${MINERVA_SNAPSHOT_KEEP:-1}"
if ! [[ "$keep" =~ ^[0-9]+$ ]] || (( keep < 1 )); then
    echo "warning: MINERVA_SNAPSHOT_KEEP='$keep' is not a positive integer; using 1" >&2
    keep=1
fi

# On only for `1`; empty and `0` are off. Both switches make the script exit 0
# without a copy in S3, so anything else is refused rather than guessed at.
check_switch() {
    local name="$1" value="${2:-}"
    case "$value" in
        "" | 0 | 1) ;;
        *)
            echo "error: $name='$value' is not 0 or 1. No snapshot was taken." >&2
            exit 1
            ;;
    esac
}
local_only="${MINERVA_SNAPSHOT_LOCAL_ONLY:-0}"
dry_run="${MINERVA_SNAPSHOT_DRY_RUN:-0}"
check_switch MINERVA_SNAPSHOT_LOCAL_ONLY "$local_only"
check_switch MINERVA_SNAPSHOT_DRY_RUN "$dry_run"

remote="${MINERVA_SNAPSHOT_REMOTE:-}"
remote="${remote%/}"

# Print what would stop the push, or nothing.
offsite_settings_problem() {
    if [[ "$remote" != s3://?*/?* ]]; then
        echo "MINERVA_SNAPSHOT_REMOTE is not set to s3://<bucket>/<prefix>"
        return
    fi
    if [[ "${MINERVA_SNAPSHOT_AGE_RECIPIENT:-}" != age1* ]]; then
        echo "MINERVA_SNAPSHOT_AGE_RECIPIENT is not set to an age public key (age1…)"
        return
    fi
    local tool
    for tool in aws zstd age; do
        if ! command -v "$tool" >/dev/null 2>&1; then
            echo "$tool not found on PATH"
            return
        fi
    done
}

timestamp=$(date -u +%Y%m%dT%H%M%SZ)
snapshot_name="${timestamp}-${reason_slug}"
snapshot_dir="$snapshot_root/$snapshot_name"

problem=""
if [[ "$local_only" != 1 ]]; then
    problem=$(offsite_settings_problem)
fi

if [[ "$dry_run" == 1 ]]; then
    scan_older_snapshots "$snapshot_name"
    # Counts the snapshot this run WOULD have taken, since that is the one
    # whose arrival does the evicting.
    overflow_count=$(( ${#prunable_snapshots[@]} + 1 - keep ))
    echo "dry run: nothing written." >&2
    echo "  ${#prunable_snapshots[@]} prunable + ${#protected_snapshots[@]} protected snapshot(s); keep=$keep" >&2
    if [[ "$local_only" == 1 ]]; then
        echo "  local only: would push nothing and would prune 0" >&2
    elif [[ -n "$problem" ]]; then
        echo "  a real run would fail: $problem" >&2
    else
        echo "  would push the new snapshot to $remote" >&2
    fi
    if [[ "$local_only" != 1 ]]; then
        if (( overflow_count > 0 )); then
            echo "  would prune $overflow_count, each only if S3 has a complete copy:" >&2
            for old in "${prunable_snapshots[@]:0:$overflow_count}"; do
                echo "    $(describe_snapshot "$old")" >&2
            done
        else
            echo "  would prune 0" >&2
        fi
    fi
    if (( ${#protected_snapshots[@]} > 0 )); then
        echo "  protected, never pruned:" >&2
        for kept in "${protected_snapshots[@]}"; do
            echo "    $(describe_snapshot "$kept")" >&2
        done
    fi
    exit 0
fi

if [[ -n "$problem" ]]; then
    echo "error: $problem. No snapshot was taken." >&2
    echo "  Rerun the command you ran, make included, under: direnv exec . <command>" >&2
    echo "  Offline only: MINERVA_SNAPSHOT_LOCAL_ONLY=1 keeps the copy on this machine." >&2
    exit 1
fi

mkdir -p "$snapshot_root"
# Plain mkdir: two runs with the same reason in the same second must not share a
# directory. The second would find the first's marker and skip its own upload.
if ! mkdir "$snapshot_dir" 2>/dev/null; then
    echo "error: $snapshot_dir already exists, or cannot be created. Run it again." >&2
    exit 1
fi

# A copy that stops partway, on a full disk say, can leave 11 GB behind.
report_incomplete_copy() {
    echo "error: the copy did not finish. No snapshot was taken." >&2
    echo "  $snapshot_dir is incomplete ($(du -sh "$snapshot_dir" 2>/dev/null | cut -f1))." >&2
    echo "  Delete it with: rm -rf \"$snapshot_dir\"" >&2
}
trap report_incomplete_copy EXIT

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
trap - EXIT

if [[ "$local_only" == 1 ]]; then
    echo "local only: $snapshot_name was NOT pushed off-site, and nothing was pruned." >&2
    echo "$snapshot_dir"
    exit 0
fi

# The push. Its failure is this script's failure: the caller must not go on to
# change the database with the only copy on this disk. QUIET: no transfer bar
# (see snapshot-offsite.sh). stdout is kept for the snapshot path.
if ! MINERVA_SNAPSHOT_QUIET=1 "$repo_root/scripts/snapshot-offsite.sh" "$snapshot_dir" >&2; then
    echo "error: the off-site push FAILED. Do not go on with the operation." >&2
    echo "  The snapshot is kept locally, and nothing was pruned: $snapshot_dir" >&2
    echo "  Retry with: direnv exec . scripts/snapshot-offsite.sh $snapshot_dir" >&2
    exit 1
fi

# One listing of the bucket decides what may be deleted. Lines are
# `<date> <time> <size> <key>`. Ours was just pushed, so an empty listing
# (exit 1) is a failure too.
aws_cmd=(aws)
if [[ -n "${MINERVA_SNAPSHOT_AWS_PROFILE:-}" ]]; then
    aws_cmd+=(--profile "$MINERVA_SNAPSHOT_AWS_PROFILE")
fi
offsite_listing=$("${aws_cmd[@]}" s3 ls --recursive "$remote/") || offsite_listing=""

remote_path="${remote#s3://}"
remote_prefix="${remote_path#*/}"
# Exact key: a lookalike such as OFFSITE.txt.bak must not pass for the marker.
is_offsite() {
    local name="$1"
    awk -v key="$remote_prefix/$name/OFFSITE.txt" \
        '$4 == key { found = 1 } END { exit !found }' <<<"$offsite_listing"
}

# Rotation: keep the N most recent PRUNABLE snapshots, this run's included.
# Scanned after the push, which takes minutes, so a KEEP file added meanwhile
# counts. No mapfile: this also runs under macOS's /bin/bash 3.2.
prune_older_snapshots() {
    scan_older_snapshots "$snapshot_name"
    local overflow_count=$(( ${#prunable_snapshots[@]} + 1 - keep )) old
    (( overflow_count > 0 )) || return 0
    for old in "${prunable_snapshots[@]:0:$overflow_count}"; do
        if is_offsite "$old"; then
            echo "pruning $(describe_snapshot "$old"); S3 has it" >&2
            rm -rf -- "${snapshot_root:?}/$old"
        elif [[ ! -f "$snapshot_root/$old/manifest.txt" ]]; then
            echo "kept $old: incomplete, either interrupted or still being taken" >&2
        else
            echo "kept $(describe_snapshot "$old"): not in S3 yet. If no other session is" >&2
            echo "  pushing it: direnv exec . scripts/snapshot-offsite.sh $snapshot_root/$old" >&2
        fi
    done
}

# Nothing in S3 expires, so say what it adds up to on every run. $0.004 per
# GB-month is Glacier Instant Retrieval's list price in us-east-1 (2026-12), so
# this reads low for copies still in Standard. An AWS Budget is the check that
# does not depend on anyone reading this line.
report_offsite_cost() {
    local limit="${MINERVA_SNAPSHOT_COST_WARN:-5}" totals count gb cost over prefix=""
    if ! [[ "$limit" =~ ^[0-9]+(\.[0-9]+)?$ ]]; then
        echo "warning: MINERVA_SNAPSHOT_COST_WARN='$limit' is not a dollar amount; using 5" >&2
        limit=5
    fi
    totals=$(awk -v limit="$limit" '
        { bytes += $3 }
        $4 ~ /\/OFFSITE\.txt$/ { count++ }
        END {
            gb = bytes / (1024 * 1024 * 1024)
            cost = gb * 0.004
            printf "%d %.0f %.2f %d", count, gb, cost, (cost > limit + 0)
        }' <<<"$offsite_listing")
    read -r count gb cost over <<<"$totals"
    if (( over )); then
        prefix="warning: "
    fi
    echo "${prefix}off-site: $count snapshots, $gb GB, about \$$cost/month" >&2
    if (( over )); then
        echo "  That is over MINERVA_SNAPSHOT_COST_WARN (\$$limit). Raise it, or add an age" >&2
        echo "  limit to the bucket: see docs/MEMORY.md, \"Off-site copies\"." >&2
    fi
}

if [[ -n "$offsite_listing" ]]; then
    prune_older_snapshots
    report_offsite_cost
else
    echo "warning: pushed, but could not list $remote/, so nothing was pruned." >&2
fi

echo "$snapshot_dir"
