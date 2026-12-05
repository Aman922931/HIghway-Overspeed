#!/data/data/com.termux/files/usr/bin/bash
set -e
termux-wake-lock || true
export SMS_GATEWAY_TOKEN="${SMS_GATEWAY_TOKEN:-change-this-token}"
export SMS_GATEWAY_PORT="${SMS_GATEWAY_PORT:-8080}"
# Optional for dual-SIM phones: export SMS_SIM_SLOT=0 or 1
python gateway_server.py
