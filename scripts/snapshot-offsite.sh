#!/usr/bin/env bash
# Push one snapshot directory off-site: zstd-compress each file and upload it to
# the S3 bucket named by $MINERVA_SNAPSHOT_REMOTE, with checksums (#962).
#
# Usage:
#   scripts/snapshot-offsite.sh data/snapshots/<timestamp>-<reason>
#
# snapshot-db.sh calls this on each snapshot it is about to prune, and keeps
# the local copy if it fails. Run it by hand to push one you want off-site now,
# e.g. a KEEP-protected baseline that rotation never prunes.
#
# Environment (set in .envrc; see .envrc.example):
#   MINERVA_SNAPSHOT_REMOTE       s3://<bucket>/snapshots   (required)
#   MINERVA_SNAPSHOT_AWS_PROFILE  AWS CLI profile to use     (optional)
#
# Layout written to <remote>/<snapshot-name>/:
#   <file>.zst     one per snapshot file, `zstd -T0 --long=27 -3`
#   SHA256SUMS     sha256 of the UNcompressed files, so a restore verifies the
#                  bytes it ends up with, not the bytes it downloaded
#   OFFSITE.txt    tool versions and flags. Uploaded LAST: its presence is what
#                  marks the copy complete, so an interrupted upload never looks
#                  restorable. snapshot-restore.sh refuses a copy without it.
#
# `*-shm` files are skipped: they are SQLite's shared-memory index, rebuilt on
# open. `*-wal` files are kept even when empty. A snapshot taken by the cp
# fallback in snapshot-db.sh carries committed data in its WAL.
#
# A snapshot already off-site (its OFFSITE.txt exists, by exact name) is
# skipped and the script exits 0. If the remote cannot be listed, the script
# fails, and snapshot-db.sh keeps the local copy. The backup user cannot delete, and the bucket is versioned,
# so re-uploading would only pay for a second copy of the same bytes.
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
remote="${MINERVA_SNAPSHOT_REMOTE:-}"
if [[ -z "$remote" ]]; then
    echo "error: MINERVA_SNAPSHOT_REMOTE is not set (e.g. s3://<bucket>/snapshots)" >&2
    exit 1
fi
for tool in zstd aws; do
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
    local listing rc=0
    listing=$("${aws_cmd[@]}" s3 ls "$1/") || rc=$?
    case $rc in
        0) grep -qE '^[0-9-]+ [0-9:]+ +[0-9]+ OFFSITE\.txt$' <<<"$listing" ;;
        1) return 1 ;;
        *)
            echo "error: could not list $1/ (aws exit $rc)" >&2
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
    zstd -q -T0 --long=27 -3 -o "$staging/$f.zst" -- "$src/$f"
done
(cd "$src" && sha256 "${files[@]}") > "$staging/SHA256SUMS"
{
    echo "snapshot: $name"
    echo "source_host: $(hostname)"
    echo "compressor: $(zstd --version)"
    echo "flags: zstd -T0 --long=27 -3"
    echo "decompress: zstd -d --long=27"
    echo "checksums: SHA256SUMS covers the uncompressed files"
    echo "skipped: *-shm (SQLite shared-memory index, rebuilt on open)"
    echo "uploaded_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > "$staging/OFFSITE.txt"

echo "$name: uploading $(du -sh "$staging" | cut -f1) to $dest/" >&2
"${aws_cmd[@]}" s3 cp --recursive --only-show-errors --exclude OFFSITE.txt "$staging/" "$dest/"
# The completion marker, last. See the header.
"${aws_cmd[@]}" s3 cp --only-show-errors "$staging/OFFSITE.txt" "$dest/OFFSITE.txt"

echo "$name: off-site at $dest/" >&2
