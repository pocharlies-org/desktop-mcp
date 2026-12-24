#!/bin/bash
# Starts and supervises the daemon VIA LAUNCHSERVICES. `open` is mandatory: it places
# the process in the user's Aqua session, the only one with a WindowServer connection.
# A direct exec from launchd or over SSH captures nothing and fails with
# "could not create image from display".
BASE="${DESKTOP_MCP_HOME:-$(cd "$(dirname "$0")" && pwd)}"
[ -f "$BASE/env" ] && . "$BASE/env"
APP="${DESKTOP_MCP_APP:-$BASE/DesktopMCP.app}"
PORT="${DESKTOP_MCP_PORT:-8811}"
up() {
  if [ -n "${DESKTOP_MCP_SOCKET_DIR:-}" ]; then
    # A real connection: a socket file outlives the server that made it.
    python3 -c 'import socket,sys; socket.socket(socket.AF_UNIX).connect(sys.argv[1])' \
      "$DESKTOP_MCP_SOCKET_DIR/daemon.sock" >/dev/null 2>&1
  else
    /usr/bin/nc -z 127.0.0.1 "$PORT" >/dev/null 2>&1
  fi
}

if ! up; then
  /usr/bin/open -a "$APP" || exit 1
  for _ in $(seq 1 20); do up && break; sleep 1; done
fi
up || exit 1

# Exit non-zero when the server dies so KeepAlive brings it back.
while up; do sleep 10; done
exit 1
