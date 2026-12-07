#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CURRENT_USER="$(whoami)"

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
