#!/usr/bin/env bash
# Bring one off-site snapshot back: download, decompress, verify checksums, and
# check the DB. Never touches data/index.sqlite (#962).
#
# Usage:
#   scripts/snapshot-restore.sh --list
#   scripts/snapshot-restore.sh <snapshot-name> [dest-dir] [--full-check | --no-check]
#
# dest-dir defaults to data/snapshots/<snapshot-name>/, which makes the
# restored copy an ordinary local snapshot. Promoting it to the live DB stays a
# manual step, done with the server stopped:
#
#     cp data/snapshots/<name>/index.sqlite data/index.sqlite
#
# A dest-dir that exists and is not empty is refused. The download lands in a
# sibling `.partial` directory, which is renamed into place only after every
# checksum matches, so a failed restore leaves nothing behind.
#
# DB check on index.sqlite after the checksums:
#   (default)      PRAGMA quick_check — 154 s on the ~11 GB index (2026-12-18)
#   --full-check   PRAGMA integrity_check — stricter, slower
#   --no-check     skip it; the checksums alone prove the bytes match the upload
#
# Environment: MINERVA_SNAPSHOT_REMOTE and MINERVA_SNAPSHOT_AWS_PROFILE, as for
# snapshot-offsite.sh. MINERVA_DATA_DIR overrides data/ (used by the tests).
#
# Measured on the ~11 GB index (2026-12-18): 114 s to download 3.66 GB,
# 26 s to decompress and verify.
#
# Role: workflow

set -euo pipefail

usage() {
    echo "usage: $0 --list" >&2
    echo "       $0 <snapshot-name> [dest-dir] [--full-check | --no-check]" >&2
    exit 1
}

check="quick_check"
list=0
positional=()
for arg in "$@"; do
    case "$arg" in
        --list) list=1 ;;
        --full-check) check="integrity_check" ;;
        --no-check) check="" ;;
        -*) usage ;;
        *) positional+=("$arg") ;;
    esac
done

remote="${MINERVA_SNAPSHOT_REMOTE:-}"
if [[ -z "$remote" ]]; then
    echo "error: MINERVA_SNAPSHOT_REMOTE is not set (e.g. s3://<bucket>/snapshots)" >&2
    exit 1
fi
remote="${remote%/}"

aws_cmd=(aws)
if [[ -n "${MINERVA_SNAPSHOT_AWS_PROFILE:-}" ]]; then
    aws_cmd+=(--profile "$MINERVA_SNAPSHOT_AWS_PROFILE")
fi

if (( list )); then
    "${aws_cmd[@]}" s3 ls "$remote/" | awk '$1 == "PRE" { sub("/$", "", $2); print $2 }'
    exit 0
fi

if (( ${#positional[@]} < 1 || ${#positional[@]} > 2 )); then
    usage
fi
name="${positional[0]}"
if [[ "$name" == */* || "$name" == .* ]]; then
    echo "error: '$name' is a snapshot name, not a path" >&2
    exit 1
fi

for tool in zstd aws; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        echo "error: $tool not found on PATH" >&2
        exit 1
    fi
done
if [[ -n "$check" ]] && ! command -v sqlite3 >/dev/null 2>&1; then
    echo "error: sqlite3 not found on PATH (or pass --no-check)" >&2
    exit 1
fi

repo_root=$(cd "$(dirname "$0")/.." && pwd)
data_dir="${MINERVA_DATA_DIR:-$repo_root/data}"
dest="${positional[1]:-$data_dir/snapshots/$name}"
dest="${dest%/}"

if [[ -e "$dest" ]] && [[ -n "$(ls -A "$dest" 2>/dev/null)" ]]; then
    echo "error: $dest exists and is not empty; refusing to overwrite" >&2
    exit 1
fi

src="$remote/$name"
if ! "${aws_cmd[@]}" s3 ls "$src/OFFSITE.txt" >/dev/null 2>&1; then
    echo "error: $src/ has no OFFSITE.txt; the copy is missing or incomplete" >&2
    exit 1
fi

partial="$dest.partial"
rm -rf -- "$partial"
mkdir -p "$partial"
trap 'rm -rf -- "$partial"' EXIT

if command -v sha256sum >/dev/null 2>&1; then
    sha256_check() { sha256sum -c --quiet "$@"; }
else
    sha256_check() { shasum -a 256 -c --quiet "$@"; }
fi

echo "$name: downloading from $src/" >&2
"${aws_cmd[@]}" s3 cp --recursive --only-show-errors "$src/" "$partial/"

echo "$name: decompressing" >&2
for z in "$partial"/*.zst; do
    zstd -q -d --long=27 --rm -o "${z%.zst}" -- "$z"
done

echo "$name: verifying checksums" >&2
if ! (cd "$partial" && sha256_check SHA256SUMS); then
    echo "error: checksum mismatch; nothing restored" >&2
    exit 1
fi

if [[ -n "$check" && -f "$partial/index.sqlite" ]]; then
    echo "$name: PRAGMA $check (minutes on a full-size DB)" >&2
    result=$(sqlite3 -readonly "$partial/index.sqlite" "PRAGMA $check;" | head -5)
    if [[ "$result" != "ok" ]]; then
        echo "error: $check reported:" >&2
        echo "$result" >&2
        exit 1
    fi
    echo "$check: ok" >&2
fi

mkdir -p "$(dirname "$dest")"
rmdir "$dest" 2>/dev/null || true
mv -- "$partial" "$dest"
trap - EXIT

echo "$name: restored to $dest" >&2
echo "$dest"
