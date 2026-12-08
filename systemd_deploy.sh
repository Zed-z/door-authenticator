#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CURRENT_USER="$(whoami)"

SERVER_ENV="$REPO_DIR/server/.env"
TERMINAL_ENV="$REPO_DIR/terminal/.env"

read_api_key() {
    local env_file="$1"
    local key_count

    if [[ ! -f "$env_file" ]]; then
        printf ''
        return
    fi

    key_count="$(grep -c '^DOOR_AUTHENTICATOR_API_KEY=' "$env_file" || true)"
    if [[ "$key_count" -gt 1 ]]; then
        echo "Error: Multiple DOOR_AUTHENTICATOR_API_KEY entries in $env_file" >&2
        exit 1
    fi

    sed -n 's/^DOOR_AUTHENTICATOR_API_KEY=//p' "$env_file"
}

SERVER_API_KEY="$(read_api_key "$SERVER_ENV")"
TERMINAL_API_KEY="$(read_api_key "$TERMINAL_ENV")"

if [[ -n "$SERVER_API_KEY" && -n "$TERMINAL_API_KEY" && "$SERVER_API_KEY" != "$TERMINAL_API_KEY" ]]; then
    echo "Error: API keys differ between server/.env and terminal/.env" >&2
    echo "Set them to the same value before deploying." >&2
    exit 1
fi

API_KEY="$SERVER_API_KEY"
if [[ -z "$API_KEY" ]]; then
    API_KEY="$TERMINAL_API_KEY"
fi
if [[ -z "$API_KEY" ]]; then
    API_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
fi

if [[ ! "$API_KEY" =~ ^[a-f0-9]{64}$ ]]; then
    echo "Error: DOOR_AUTHENTICATOR_API_KEY must be 64 lowercase hexadecimal characters." >&2
    exit 1
fi

write_api_key() {
    local env_file="$1"
    local tmp_file

    umask 077
    tmp_file="$(mktemp "${env_file}.XXXXXX")"
    if [[ -f "$env_file" ]]; then
        awk '!/^DOOR_AUTHENTICATOR_API_KEY=/' "$env_file" > "$tmp_file"
    fi
    printf 'DOOR_AUTHENTICATOR_API_KEY=%s\n' "$API_KEY" >> "$tmp_file"
    chmod 600 "$tmp_file"
    mv "$tmp_file" "$env_file"
}

write_api_key "$SERVER_ENV"
write_api_key "$TERMINAL_ENV"

SERVICES=(
    "server:door-authenticator-server.service"
    "terminal:door-authenticator-terminal.service"
)

for ENTRY in "${SERVICES[@]}"; do
    SUBDIR="${ENTRY%%:*}"
    SERVICE_NAME="${ENTRY#*:}"
    APP_DIR="$REPO_DIR/$SUBDIR"
    TEMPLATE_FILE="$APP_DIR/$SERVICE_NAME.template"
    TARGET_FILE="/etc/systemd/system/$SERVICE_NAME"

    if [[ ! -f "$TEMPLATE_FILE" ]]; then
        echo "Error: Template not found at $TEMPLATE_FILE" >&2
        exit 1
    fi

    echo "Configuring $SERVICE_NAME for user '$CURRENT_USER' in '$APP_DIR'..."

    sed -e "s|{{APP_DIR}}|$APP_DIR|g" \
        -e "s|{{USER}}|$CURRENT_USER|g" \
        "$TEMPLATE_FILE" | sudo tee "$TARGET_FILE" > /dev/null
done

sudo systemctl daemon-reload

for ENTRY in "${SERVICES[@]}"; do
    SERVICE_NAME="${ENTRY#*:}"
    sudo systemctl enable "$SERVICE_NAME"
    sudo systemctl restart "$SERVICE_NAME"
    echo "$SERVICE_NAME installed and started."
done
