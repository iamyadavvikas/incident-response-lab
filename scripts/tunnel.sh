#!/bin/bash
set -e

PID_FILE=/tmp/ir-lab-tunnel.pid
LOG_FILE=/tmp/ir-lab-tunnel.log
SUBDOMAIN=ir-lab
LOCAL_PORT=8081

start_tunnel() {
  local restart="$1"
  if [ -z "$restart" ] && [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "Tunnel already running (PID $(cat "$PID_FILE"))"
    exit 0
  fi
  while true; do
    echo "$(date): Starting tunnel..." >> "$LOG_FILE"
    ssh -o StrictHostKeyChecking=no \
        -o ServerAliveInterval=30 \
        -o ServerAliveCountMax=3 \
        -o ExitOnForwardFailure=yes \
        -R "$SUBDOMAIN":80:localhost:"$LOCAL_PORT" serveo.net \
        >> "$LOG_FILE" 2>&1
    echo "$(date): Tunnel exited. Reconnecting in 5s..." >> "$LOG_FILE"
    sleep 5
  done &
  echo $! > "$PID_FILE"
  sleep 6
  URL=$(grep -o "https://$SUBDOMAIN[^ ]*\.serveousercontent\.com" "$LOG_FILE" | tail -1)
  echo "Tunnel started: $URL"
}

stop_tunnel() {
  if [ -f "$PID_FILE" ]; then
    kill "$(cat "$PID_FILE")" 2>/dev/null && echo "Tunnel stopped" || echo "Tunnel not running"
    rm -f "$PID_FILE"
  fi
}

case "${1:-start}" in
  start)   start_tunnel ;;
  stop)    stop_tunnel ;;
  restart) stop_tunnel; sleep 1; start_tunnel restart ;;
  url)
    URL=$(grep -o "https://$SUBDOMAIN[^ ]*\.serveousercontent\.com" "$LOG_FILE" | tail -1)
    echo "${URL:-Tunnel not running}"
    ;;
  *)
    echo "Usage: $0 {start|stop|restart|url}"
    exit 1
    ;;
esac