#!/bin/sh
# Start the pin-auth app.
# Secrets are loaded from a file outside the repo (never commit it).
# Override the location with: SECRETS_FILE=/path/to/file sh start-app.sh

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_FILE="app_minimal.py"
PORT="9999"
SECRETS_FILE="${SECRETS_FILE:-$HOME/.pin_auth_secrets.env}"

cd "$APP_DIR" || exit 1

if [ ! -f "$SECRETS_FILE" ]; then
    echo "ERROR: secrets file not found: $SECRETS_FILE" >&2
    echo "Create it as described in settings.py." >&2
    exit 1
fi

set -a
. "$SECRETS_FILE"
set +a

: "${OTP_SECRET:?OTP_SECRET is not set in $SECRETS_FILE}"
: "${SESSION_SECRET:?SESSION_SECRET is not set in $SECRETS_FILE}"

exec python -m streamlit run "$APP_FILE" --server.headless true --server.port "$PORT" --browser.gatherUsageStats=false