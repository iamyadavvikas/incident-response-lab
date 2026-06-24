#!/usr/bin/env bash
# Incident 002: Inject high latency into mock external API
# Simulates a 3rd-party dependency slowing down

set -euo pipefail

LATENCY_MS="${1:-2000}"
ERROR_RATE="${2:-0.0}"
TARGET="${3:-http://localhost:8001}"

echo "=== Incident 002: Injecting Latency ==="
echo "Target: $TARGET"
echo "Latency: ${LATENCY_MS}ms"
echo "Error Rate: ${ERROR_RATE}"
echo ""

# The mock-external-api reads these from environment, but we'll use
# docker exec to update them at runtime if running in Docker

# Option 1: Docker Compose (recommended)
echo "Attempting Docker injection..."
if docker ps | grep -q mock-external-api; then
    CONTAINER_ID=$(docker ps -q -f name=mock-external-api)
    echo "Found container: $CONTAINER_ID"

    docker exec -e LATENCY_MS="$LATENCY_MS" "$CONTAINER_ID" \
        sh -c "echo 'import os; os.environ[\"EXTERNAL_API_LATENCY_MS\"]=\"$LATENCY_MS\"; os.environ[\"EXTERNAL_API_ERROR_RATE\"]=\"$ERROR_RATE\"' > /tmp/inject.py && python3 -c \"
import os, signal, subprocess, sys, time

# Set env vars
os.environ['EXTERNAL_API_LATENCY_MS'] = '$LATENCY_MS'
os.environ['EXTERNAL_API_ERROR_RATE'] = '$ERROR_RATE'

# Find and send HUP to uvicorn to restart
pid = subprocess.check_output(['pgrep', 'uvicorn']).decode().strip()
print(f'Sending SIGHUP to PID {pid}')
os.kill(int(pid), signal.SIGHUP)
print('Injected. API will reload with new latency settings.')
\""

    echo "Latency injected."
else
    echo "WARNING: Could not find mock-external-api container."
    echo "Make sure the stack is running: docker compose up -d"
    exit 1
fi
