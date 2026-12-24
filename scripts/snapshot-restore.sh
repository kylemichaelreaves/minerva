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
# A dest-dir that exists and is not empty is refused, both before the download
# and again before the final rename. The download lands in a sibling `.partial`
# directory, which is renamed into place only after every file is verified:
# each one must be listed in SHA256SUMS and match it, so an extra object in the
# remote folder fails the restore instead of riding along unchecked. A failed
# restore leaves nothing behind.
#
# DB check on index.sqlite after the checksums:
#   (default)      PRAGMA quick_check — 154 s on the ~11 GB index (2026-12-18)
#   --full-check   PRAGMA integrity_check — stricter, slower
#   --no-check     skip it; the checksums alone prove the bytes match the upload
#
# Environment: MINERVA_SNAPSHOT_REMOTE and MINERVA_SNAPSHOT_AWS_PROFILE, as for
# snapshot-offsite.sh. MINERVA_DATA_DIR overrides data/ (used by the tests).
# MINERVA_SNAPSHOT_QUIET, when set, turns off the download's progress output.
#
# Encrypted copies (#964): when OFFSITE.txt says `encryption: age -r <key>`,
# the age private key is needed. It is read once, before the download, from
#   - the file named by MINERVA_SNAPSHOT_AGE_IDENTITY, if set; else
#   - stdin, when stdin is not a terminal, e.g. piped from a password manager:
#       op read 'op://<vault>/<item>/<field>' | scripts/snapshot-restore.sh <name>
#     or, for a key stored as a 1Password document (the whole key file):
#       op document get <title> | scripts/snapshot-restore.sh <name>
#   - a hidden prompt, when it is.
# The key is checked against the copy's recipient before anything is
# downloaded, and is handed to `age` through a pipe, never written to disk.
# Copies made without encryption restore as before and never ask for a key.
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

src="$remote/$name"
if ! marker_exists "$src"; then
    echo "error: $src/ has no OFFSITE.txt; the copy is missing or incomplete" >&2
    exit 1
fi

# Encrypted? Read the marker before the download (it is small) so a missing or
# wrong key fails in seconds, not after minutes of downloading.
marker=$("${aws_cmd[@]}" s3 cp --only-show-errors "$src/OFFSITE.txt" -)
recipient=$(sed -nE 's/^encryption: age -r (age1[0-9a-z]+)$/\1/p' <<<"$marker")
identity=""
if [[ -n "$recipient" ]]; then
    for tool in age age-keygen; do
        if ! command -v "$tool" >/dev/null 2>&1; then
            echo "error: $src/ is age-encrypted and $tool is not on PATH" >&2
            exit 1
        fi
    done
    if [[ -n "${MINERVA_SNAPSHOT_AGE_IDENTITY:-}" ]]; then
        identity=$(<"$MINERVA_SNAPSHOT_AGE_IDENTITY")
    elif [[ -t 0 ]]; then
        read -rs -p "age private key for $name (AGE-SECRET-KEY-…): " identity
        echo >&2
    else
        identity=$(cat)
    fi
    if [[ -z "$identity" ]]; then
        echo "error: $src/ is age-encrypted; no private key was given" >&2
        exit 1
    fi
    derived=$(age-keygen -y <(printf '%s\n' "$identity") 2>/dev/null || true)
    if [[ "$derived" != "$recipient" ]]; then
        echo "error: that private key does not match this copy's recipient ($recipient)" >&2
        exit 1
    fi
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

# Progress for the download: same rule as snapshot-offsite.sh, aws's bar only
# when stdout is a terminal and MINERVA_SNAPSHOT_QUIET is unset.
quiet=(--only-show-errors)
if [[ -t 1 && -z "${MINERVA_SNAPSHOT_QUIET:-}" ]]; then
    quiet=()
fi
echo "$name: downloading from $src/" >&2
"${aws_cmd[@]}" s3 cp --recursive ${quiet[@]+"${quiet[@]}"} "$src/" "$partial/"

shopt -s nullglob
compressed=("$partial"/*.zst "$partial"/*.zst.age)
shopt -u nullglob
if (( ${#compressed[@]} == 0 )); then
    echo "error: $src/ has no compressed files; nothing to restore" >&2
    exit 1
fi
if [[ ! -f "$partial/SHA256SUMS" ]]; then
    echo "error: $src/ has no SHA256SUMS; cannot verify" >&2
    exit 1
fi

echo "$name: decompressing ${#compressed[@]} files" >&2
for z in "${compressed[@]}"; do
    case "$z" in
        *.zst.age)
            if [[ -z "$identity" ]]; then
                echo "error: $(basename "$z") is encrypted but OFFSITE.txt names no recipient" >&2
                exit 1
            fi
            age -d -i <(printf '%s\n' "$identity") -- "$z" | zstd -q -d --long=27 -o "${z%.zst.age}"
            rm -- "$z"
            ;;
        *) zstd -q -d --long=27 --rm -o "${z%.zst}" -- "$z" ;;
    esac
done

# Every file must be one SHA256SUMS names: `-c` checks the listed files but
# says nothing about others, which would otherwise be moved into place
# unverified. Lines are `<64 hex><space><space or *><name>`.
unlisted=$(comm -13 \
    <(sed -E 's/^[0-9a-f]{64} [ *]//' "$partial/SHA256SUMS" | sort) \
    <(cd "$partial" && ls -A | grep -vxE 'SHA256SUMS|OFFSITE\.txt' | sort))
if [[ -n "$unlisted" ]]; then
    echo "error: not in SHA256SUMS, so unverified; nothing restored:" >&2
    echo "$unlisted" | sed 's/^/  /' >&2
    exit 1
fi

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

# Re-check the destination: the download takes minutes. If anything appeared
# there meanwhile, `mv` would nest .partial inside it and report success.
mkdir -p "$(dirname "$dest")"
rmdir "$dest" 2>/dev/null || true
if [[ -e "$dest" ]]; then
    echo "error: $dest was filled during the download; refusing to overwrite" >&2
    exit 1
fi
mv -- "$partial" "$dest"
trap - EXIT

echo "$name: restored to $dest" >&2
echo "$dest"
