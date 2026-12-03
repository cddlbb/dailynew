#!/usr/bin/env bash
set -Eeuo pipefail

STATE_DIR="/var/lib/tailscale"
SOCKET="/var/run/tailscale/tailscaled.sock"

echo "[Tailscale] Preparing directories..."
sudo mkdir -p "$STATE_DIR" /var/run/tailscale

echo "[Tailscale] Checking daemon..."
if ! pgrep -x tailscaled >/dev/null 2>&1; then
    echo "[Tailscale] Starting tailscaled..."
    sudo nohup tailscaled \
        --state="$STATE_DIR/tailscaled.state" \
        --socket="$SOCKET" \
        >/tmp/tailscaled.log 2>&1 </dev/null &
fi

echo "[Tailscale] Waiting for daemon..."
READY=0
for i in $(seq 1 30); do
    if sudo tailscale --socket="$SOCKET" status >/dev/null 2>&1; then
        READY=1
        break
    fi
    sleep 1
done

if [ "$READY" -ne 1 ]; then
    echo "[ERROR] Tailscale daemon did not become ready."
    sudo cat /tmp/tailscaled.log || true
    exit 1
fi

echo "[Tailscale] Enabling IP forwarding..."
sudo sysctl -w net.ipv4.ip_forward=1
sudo sysctl -w net.ipv6.conf.all.forwarding=1

echo "[Tailscale] Advertising Exit Node..."
sudo tailscale --socket="$SOCKET" set --advertise-exit-node

echo "[Tailscale] Current status:"
sudo tailscale --socket="$SOCKET" status

echo "[Tailscale] Startup completed."
