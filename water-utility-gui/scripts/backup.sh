#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/crypto.sh"
export LC_ALL=C
shopt -s nullglob

# Get the selected data folder
requested="${WATER_DATA_DIR:-$ROOT/data}"
[[ -d "$requested" && ! -L "$requested" ]] || { echo 'Selected folder does not exist or is a link.' >&2; exit 1; }
DATA="$(cd -- "$requested" && pwd -P)"

# Prevent backing up the entire project
case "$ROOT" in
    "$DATA"/*) echo 'Selected folder contains the project; choose a smaller data folder.' >&2; exit 1 ;;
esac

# Protect project folders
case "$DATA" in
    "$ROOT"|"$ROOT/keys"|"$ROOT/keys/"*|"$ROOT/backups"|"$ROOT/backups/"*|"$ROOT/restored"|"$ROOT/restored/"*)
        echo 'Choose a data folder, not the project or its protected folders.' >&2; exit 1 ;;
esac

# Set backup and recovery paths
if [[ "$DATA" == "$ROOT/data" ]]; then
    BACKUPS="$ROOT/backups"
    RESTORES="$ROOT/restored"
else
    folder_id="$(printf '%s' "$DATA" | sha256sum | cut -c1-16)"
    BACKUPS="$ROOT/backups/folder-$folder_id"
    RESTORES="$ROOT/restored/folder-$folder_id"
fi

# Check for unsupported files and links
validate() {
    [[ -d "$1" && ! -L "$1" ]] || return 1
    local invalid
    invalid="$(find "$1" \( -type l -o \( ! -type f -a ! -type d \) \) -print -quit)" || return 1
    if [[ -n "$invalid" ]]; then
        echo "Unsupported entry (link or special file): $invalid" >&2
        return 1
    fi
}

# Generate hashes for all files
make_manifest() (
    cd -- "$1"
    local -a files=()
    mapfile -d '' -t files < <(find . -type f -printf '%P\0' | sort -z)
    if (( ${#files[@]} )); then
        sha256sum -- "${files[@]}"
    fi
)

# Create a new encrypted backup
create_backup() (
    umask 077
    validate "$DATA" || exit 1
    mkdir -p -- "$BACKUPS"

    # Create a temporary backup folder
    local id work
    id="$(date -u +%Y%m%dT%H%M%S.%NZ)"
    work="$(mktemp -d "$BACKUPS/.creating.XXXXXX")"
    trap 'rm -rf -- "$work"' EXIT

    # Copy and compress the data
    mkdir -- "$work/plain"
    cp -a -- "$DATA/." "$work/plain/"
    validate "$work/plain" || exit 1
    make_manifest "$work/plain" > "$work/data.sha256"
    tar -czf "$work/data.tar.gz" -C "$work/plain" .

    # Encrypt and sign the backup
    encrypt_file "$work/data.tar.gz" "$work/backup.enc"
    generate_hmac "$work/backup.enc" > "$work/backup.hmac"
    (cd "$work" && generate_hash backup.enc backup.hmac data.sha256 > backup.sha256)
    sign_file "$work/backup.sha256" "$work/backup.sig"

    # Remove unencrypted files and save the backup
    rm -rf -- "$work/plain" "$work/data.tar.gz"
    [[ ! -e "$BACKUPS/$id" ]] || exit 1
    mv -T -- "$work" "$BACKUPS/$id"
    trap - EXIT
    echo "Backup created: $id"
)

# Verify backup integrity
verify_backup() {
    local dir="$1" file
    [[ -d "$dir" && ! -L "$dir" ]] || return 1

    # Check that all required files exist
    for file in backup.enc backup.hmac data.sha256 backup.sha256 backup.sig; do
        [[ -f "$dir/$file" && ! -L "$dir/$file" ]] || return 1
    done

    # Verify the signature, hashes, and HMAC
    verify_signature "$dir/backup.sha256" "$dir/backup.sig" || return 1
    (cd "$dir" && sha256sum -c --status backup.sha256) || return 1
    verify_hmac "$dir/backup.enc" "$dir/backup.hmac" || return 1
}

# List available backups
list_backups() {
    local dir
    for dir in "$BACKUPS"/*; do
        if [[ -d "$dir" && ! -L "$dir" && "${dir##*/}" =~ ^[0-9]{8}T[0-9]{6}\.[0-9]{9}Z$ ]]; then
            printf '%s\n' "${dir##*/}"
        fi
    done
}

# Find the most recent valid backup
find_latest_verified_backup() {
    local id
    while IFS= read -r id; do
        if verify_backup "$BACKUPS/$id"; then
            printf '%s\n' "$BACKUPS/$id"
            return 0
        fi
        echo "Rejected invalid backup: $id" >&2
    done < <(list_backups | sort -r)
    echo 'No valid backup found for this folder.' >&2
    return 1
}

# Restore data from a verified backup
restore_backup() (
    umask 077
    local dir work file destination current_manifest
    dir="$(find_latest_verified_backup)" || exit 1
    work="$(mktemp -d)"
    trap 'rm -rf -- "$work"' EXIT
    mkdir "$work/plain"

    # Decrypt and extract the backup
    decrypt_file "$dir/backup.enc" "$work/data.tar.gz"
    tar -xzf "$work/data.tar.gz" -C "$work/plain" --no-same-owner --no-same-permissions
    validate "$work/plain" || exit 1

    # Check the integrity of the decrypted files
    make_manifest "$work/plain" > "$work/restored.sha256"
    cmp -s -- "$work/restored.sha256" "$dir/data.sha256" || {
        echo 'Decrypted data failed integrity verification.' >&2; exit 1;
    }

    # Restore sample data directly
    if [[ "$DATA" == "$ROOT/data" ]]; then
        mkdir -p -- "$DATA"
        cp -a -- "$work/plain/." "$DATA/"
        make_manifest "$DATA" > "$work/current.sha256"
        cmp -s -- "$work/current.sha256" "$dir/data.sha256" || {
            echo 'Sample files restored, but unexpected files remain.' >&2; exit 1;
        }
        echo "Sample data restored successfully: ${dir##*/}"
    else

        # Restore external data to a separate folder
        mkdir -p -- "$RESTORES"
        destination="$(mktemp -d "$RESTORES/recovery-${dir##*/}-XXXXXX")"
        cp -a -- "$work/plain/." "$destination/"
        echo "Verified recovery saved to: $destination"
        echo 'Original monitored folder was NOT changed.'
    fi
)

# Run the selected command
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    case "${1:-}" in
        create) create_backup ;;
        list) list_backups ;;
        verify)
            id="${2:-$(list_backups | tail -n 1)}"
            if [[ "$id" =~ ^[0-9]{8}T[0-9]{6}\.[0-9]{9}Z$ ]] && verify_backup "$BACKUPS/$id"; then
                echo "Backup verified: $id"
            else
                echo 'Backup verification FAILED (or backup not found).' >&2
                exit 1
            fi
            ;;
        restore) restore_backup ;;
        *) echo 'Usage: backup.sh {create|list|verify [id]|restore}' >&2; exit 2 ;;
    esac
fi
