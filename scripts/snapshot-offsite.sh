#!/usr/bin/env bash
# Push one snapshot directory off-site: zstd-compress each file and upload it to
# the S3 bucket named by $MINERVA_SNAPSHOT_REMOTE, with checksums (#962).
#
# Usage:
#   scripts/snapshot-offsite.sh data/snapshots/<timestamp>-<reason>
#
# snapshot-db.sh calls this on each snapshot it takes, and fails if it fails.
# Run it by hand to retry a push that failed.
#
# Environment (set in .envrc; see .envrc.example):
#   MINERVA_SNAPSHOT_REMOTE       s3://<bucket>/snapshots   (required)
#   MINERVA_SNAPSHOT_AWS_PROFILE  AWS CLI profile to use     (optional)
#   MINERVA_SNAPSHOT_AGE_RECIPIENT  age public key (age1…)   (required)
#   MINERVA_SNAPSHOT_QUIET        set: no transfer progress  (optional;
#                                 snapshot-db.sh sets it)
#
# With MINERVA_SNAPSHOT_AGE_RECIPIENT set, each compressed file is encrypted
# with `age -r <recipient>` before it leaves the machine (#964). The snapshots
# carry conversations.sqlite (chat history), and SSE-S3 alone leaves that
# readable to the provider. Only the public key is needed here; the private
# key lives in the operator's password manager and is supplied at restore
# time (see snapshot-restore.sh). Unset, the script refuses, unless
# MINERVA_SNAPSHOT_PLAINTEXT=1 says an unencrypted copy is wanted; OFFSITE.txt
# then records `encryption: none`.
#
# Layout written to <remote>/<snapshot-name>/:
#   <file>.zst     one per snapshot file, `zstd -T0 --long=27 -3`
#   <file>.zst.age   instead, when encrypting
#   SHA256SUMS     sha256 of the UNcompressed files, so a restore verifies the
#                  bytes it ends up with, not the bytes it downloaded
#   OFFSITE.txt    tool versions and flags. Uploaded LAST: its presence is what
#                  marks the copy complete, so an interrupted upload never looks
#                  restorable. snapshot-restore.sh refuses a copy without it.
#
# Snapshot files go straight to Glacier Instant Retrieval (#1080): about 1.4
# cents a month per snapshot instead of 8, downloads still start immediately,
# and each object is billed for at least 90 days. OFFSITE.txt stays in Standard
# because every restore reads it.
#
# `*-shm` files are skipped: they are SQLite's shared-memory index, rebuilt on
# open. `*-wal` files are kept even when empty. A snapshot taken by the cp
# fallback in snapshot-db.sh carries committed data in its WAL.
#
# A snapshot already off-site (its OFFSITE.txt exists, by exact name) is
# skipped and the script exits 0. If the remote cannot be listed, the script
# fails, and snapshot-db.sh keeps the local copy. The backup user cannot delete,
# and the bucket is versioned, so re-uploading would only pay for a second copy
# of the same bytes.
#
# Measured on the ~11 GB index (2026-12-18): 9 s to compress to 3.66 GB,
# 22 s to checksum, 174 s to upload at ~168 Mbps.
#
# Role: workflow

set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "usage: $0 <snapshot-dir>" >&2
    exit 1
fi

src="${1%/}"
if [[ ! -d "$src" ]]; then
    echo "error: $src is not a directory" >&2
    exit 1
fi
# snapshot-db.sh writes manifest.txt last. Without it this is half a snapshot,
# and uploading it would mark it complete.
if [[ ! -f "$src/manifest.txt" ]]; then
    echo "error: $src has no manifest.txt, so it is an incomplete snapshot" >&2
    exit 1
fi
remote="${MINERVA_SNAPSHOT_REMOTE:-}"
if [[ -z "$remote" ]]; then
    echo "error: MINERVA_SNAPSHOT_REMOTE is not set (e.g. s3://<bucket>/snapshots)" >&2
    exit 1
fi
recipient="${MINERVA_SNAPSHOT_AGE_RECIPIENT:-}"
tools=(zstd aws)
if [[ -n "$recipient" ]]; then
    if [[ "$recipient" != age1* ]]; then
        echo "error: MINERVA_SNAPSHOT_AGE_RECIPIENT must be an age public key (age1…)" >&2
        exit 1
    fi
    tools+=(age)
elif [[ "${MINERVA_SNAPSHOT_PLAINTEXT:-}" != 1 ]]; then
    echo "error: MINERVA_SNAPSHOT_AGE_RECIPIENT is not set, so this would upload chat" >&2
    echo "  history unencrypted, to a bucket this machine cannot delete from." >&2
    echo "  Run it as: direnv exec . scripts/snapshot-offsite.sh $src" >&2
    exit 1
fi
for tool in "${tools[@]}"; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "error: $tool not found on PATH" >&2
        exit 1
    fi
done

name=$(basename "$src")
dest="${remote%/}/$name"

aws_cmd=(aws)
if [[ -n "${MINERVA_SNAPSHOT_AWS_PROFILE:-}" ]]; then
    aws_cmd+=(--profile "$MINERVA_SNAPSHOT_AWS_PROFILE")
fi

# Is <prefix>/OFFSITE.txt there? `s3 ls <key>` matches by PREFIX, so asking
# for the key directly would accept OFFSITE.txt.bak. List the folder and match
# the name exactly instead. Measured 2026-12-18: `s3 ls` exits 1 when nothing
# matches, 254 on AccessDenied and 255 on a bad profile. Only 1 means "absent".
# Any other failure stops the script, so an outage is never mistaken for an
# empty bucket.
marker_exists() {
    local prefix="$1" listing rc=0
    listing=$("${aws_cmd[@]}" s3 ls "$prefix/") || rc=$?
    case $rc in
        0) grep -qE '^[0-9-]+ [0-9:]+ +[0-9]+ OFFSITE\.txt$' <<<"$listing" ;;
        1) return 1 ;;
        *)
            echo "error: could not list $prefix/ (aws exit $rc)" >&2
            exit 1
            ;;
    esac
}

if marker_exists "$dest"; then
    echo "$name: already off-site at $dest/, skipping" >&2
    exit 0
fi

if command -v sha256sum >/dev/null 2>&1; then
    sha256() { sha256sum "$@"; }
else
    sha256() { shasum -a 256 "$@"; }
fi

staging=$(mktemp -d "${TMPDIR:-/tmp}/snapshot-offsite.XXXXXX")
trap 'rm -rf -- "$staging"' EXIT

files=()
while IFS= read -r f; do
    files+=("$f")
done < <(cd "$src" && find . -maxdepth 1 -type f ! -name '*-shm' | sed 's|^\./||' | sort)
if (( ${#files[@]} == 0 )); then
    echo "error: $src has no files to push" >&2
    exit 1
fi

echo "$name: compressing ${#files[@]} files" >&2
for f in "${files[@]}"; do
    if [[ -n "$recipient" ]]; then
        zstd -q -T0 --long=27 -3 -c -- "$src/$f" | age -r "$recipient" -o "$staging/$f.zst.age"
    else
        zstd -q -T0 --long=27 -3 -o "$staging/$f.zst" -- "$src/$f"
    fi
done
(cd "$src" && sha256 "${files[@]}") > "$staging/SHA256SUMS"
{
    echo "snapshot: $name"
    echo "source_host: $(hostname)"
    echo "compressor: $(zstd --version)"
    echo "flags: zstd -T0 --long=27 -3"
    echo "decompress: zstd -d --long=27"
    # snapshot-restore.sh reads this line to know whether it needs a key, and
    # checks the key it is given against the recipient before downloading.
    if [[ -n "$recipient" ]]; then
        echo "encryption: age -r $recipient"
    else
        echo "encryption: none"
    fi
    echo "checksums: SHA256SUMS covers the uncompressed files"
    echo "skipped: *-shm (SQLite shared-memory index, rebuilt on open)"
    echo "uploaded_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > "$staging/OFFSITE.txt"

# Progress: aws's own transfer bar, but only when someone is watching, i.e.
# stdout is a terminal and the caller isn't snapshot-db.sh, which
# sets MINERVA_SNAPSHOT_QUIET so its log keeps one line per snapshot. The
# `${a[@]+…}` form expands an empty array safely under `set -u` in bash 3.2.
quiet=(--only-show-errors)
if [[ -t 1 && -z "${MINERVA_SNAPSHOT_QUIET:-}" ]]; then
    quiet=()
fi

echo "$name: uploading $(du -sh "$staging" | cut -f1) to $dest/" >&2
"${aws_cmd[@]}" s3 cp --recursive ${quiet[@]+"${quiet[@]}"} --storage-class GLACIER_IR --exclude OFFSITE.txt "$staging/" "$dest/"
# The completion marker, last. See the header.
"${aws_cmd[@]}" s3 cp --only-show-errors "$staging/OFFSITE.txt" "$dest/OFFSITE.txt"

echo "$name: off-site at $dest/" >&2
