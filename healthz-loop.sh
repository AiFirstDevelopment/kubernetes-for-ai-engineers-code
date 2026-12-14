#!/bin/bash
# Ask /healthz five times a second for a number of seconds, then count the answers:
#   ./healthz-loop.sh 60
SECONDS_TO_RUN="${1:-60}"
END=$(( $(date +%s) + SECONDS_TO_RUN ))
ok=0
failed=0
while [ "$(date +%s)" -lt "$END" ]; do
  if [ "$(curl -s -m 2 "localhost:${PORT:-8080}/healthz")" = '{"status":"ok"}' ]; then
    ok=$((ok + 1))
  else
    failed=$((failed + 1))
  fi
  sleep 0.2
done
echo "healthz: $ok answered, $failed failed, in $SECONDS_TO_RUN seconds"
