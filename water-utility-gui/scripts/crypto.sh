#!/usr/bin/env bash
set -euo pipefail
umask 077

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
KEYS="$ROOT/keys"

# Generate a password for AES, an HMAC key, and an RSA key pair.
generate_keys() {
    mkdir -p -- "$KEYS"
    chmod 700 "$KEYS"
    if [[ -e "$KEYS/aes.pass" || -e "$KEYS/hmac.key" ||
          -e "$KEYS/private.pem" || -e "$KEYS/public.pem" ]]; then
        echo 'Keys already exist; refusing to overwrite them.' >&2
        return 1
    fi
    openssl rand -hex 32 > "$KEYS/aes.pass"
    openssl rand -hex 32 > "$KEYS/hmac.key"
    openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:2048 \
        -out "$KEYS/private.pem"
    openssl pkey -in "$KEYS/private.pem" -pubout -out "$KEYS/public.pem"
    echo 'Keys generated.'
}

# $1 = input file, $2 = output file
encrypt_file() {
    openssl enc -aes-256-cbc -salt -pbkdf2 -iter 100000 -md sha256 \
        -in "$1" -out "$2" -pass "file:$KEYS/aes.pass"
}

decrypt_file() {
    openssl enc -d -aes-256-cbc -pbkdf2 -iter 100000 -md sha256 \
        -in "$1" -out "$2" -pass "file:$KEYS/aes.pass"
}

generate_hash() {
    sha256sum "$@"
}

generate_hmac() {
    local key
    key=$(cat "$KEYS/hmac.key") || return 1
    [[ "$key" =~ ^[[:xdigit:]]{64}$ ]] || return 1
    openssl dgst -sha256 -mac HMAC -macopt "hexkey:$key" < "$1" |
        awk '{print $NF}'
}

verify_hmac() {
    local calculated stored
    calculated=$(generate_hmac "$1") || return 1
    stored=$(cat "$2") || return 1
    [[ "$calculated" == "$stored" ]]
}

sign_file() {
    openssl dgst -sha256 -sign "$KEYS/private.pem" -out "$2" "$1"
}

verify_signature() {
    openssl dgst -sha256 -verify "$KEYS/public.pem" -signature "$2" "$1" >/dev/null
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    case "${1:-}" in
        generate) generate_keys ;;
        *) echo 'Usage: crypto.sh generate' >&2; exit 2 ;;
    esac
fi
