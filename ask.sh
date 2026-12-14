#!/bin/bash
# Ask the chatbot one question: ./ask.sh "How many days ...?"
# It asks localhost:8080, the cluster; PORT=8000 asks the chatbot on the laptop.
curl -s "localhost:${PORT:-8080}/ask" --json "{\"question\": \"$1\"}" | python3 -c '
import json, sys
reply = json.load(sys.stdin)
print(reply["answer"])
print("source:", reply["source"])
print("version:", reply["version"])'
