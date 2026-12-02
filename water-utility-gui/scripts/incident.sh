#!/usr/bin/env bash
set -euo pipefail
source "$(dirname -- "${BASH_SOURCE[0]}")/backup.sh"

simulate_incident() {
    # Never modify a folder dropped in by the user.
    if [[ "$DATA" != "$ROOT/data" ]]; then
        echo 'Incident simulation is only permitted in the sample data folder in the original zip.' >&2
        return 1
    fi
    local target="$DATA/pump_config.txt"
    [[ -f "$target" && ! -L "$target" ]] || return 1
    printf '%s\n' 'SIMULATED RANSOMWARE INCIDENT' > "$target"
    echo 'Sample pump configuration intentionally modified.'
}

check_data_integrity() {
    local dir actual
    dir="$(find_latest_verified_backup)" || return 1
    validate_tree "$DATA" || return 1
    actual="$(mktemp)"
    trap 'rm -f -- "$actual"' RETURN
    make_manifest "$DATA" > "$actual" || return 1
    if cmp -s -- "$actual" "$dir/data.sha256"; then
        echo 'Operational data integrity verified: no file changes detected.'
    else
        echo 'WARNING: Monitored files were added, removed or modified since the last valid backup!!!!' >&2
        return 1
    fi
}

case "${1:-}" in
    simulate) simulate_incident ;;
    check) check_data_integrity ;;
    *) echo 'Usage: incident.sh {simulate|check}' >&2; exit 2 ;;
esac
