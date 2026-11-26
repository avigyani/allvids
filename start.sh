#!/bin/bash
# Start the YouTube PO token provider server first (it mints the tokens
# yt-dlp needs to pass YouTube's bot check), then the web server.
# The provider listens only on 127.0.0.1:4416 inside this container.

node /opt/bgutil/server/build/main.js &
POT_PID=$!

# Wait until the provider answers (or give up after ~30s — the site still
# works without it, YouTube just stays blocked).
for _ in $(seq 1 30); do
  if (echo > /dev/tcp/127.0.0.1/4416) 2>/dev/null; then
    break
  fi
  sleep 1
done

# If the provider died, log it but keep going (other platforms still work).
if ! kill -0 "$POT_PID" 2>/dev/null; then
  echo "WARNING: PO token provider is not running — YouTube downloads will likely fail."
fi

# Render sets $PORT; default to 5000 for local runs.
exec gunicorn --bind 0.0.0.0:${PORT:-5000} --workers 2 --threads 4 --timeout 300 server:app
