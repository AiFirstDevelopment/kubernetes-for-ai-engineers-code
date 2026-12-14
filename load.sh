#!/bin/bash
# Put a load on /search for a number of seconds: ./load.sh 90
# Eight loops ask the same question, one request after another. No call to Claude.
SECONDS_TO_RUN="${1:-90}"
END=$(( $(date +%s) + SECONDS_TO_RUN ))
for worker in 1 2 3 4 5 6 7 8; do
  while [ "$(date +%s)" -lt "$END" ]; do
    curl -s -o /dev/null "localhost:${PORT:-8080}/search" \
      --json '{"question": "How many days does a customer have to return a bike for a refund?"}'
  done &
done
wait
echo "load finished after $SECONDS_TO_RUN seconds"
