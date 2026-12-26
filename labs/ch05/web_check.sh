#!/usr/bin/env bash
# Start `adk web` on 127.0.0.1:8000, talk to it over its HTTP API like the browser page does, then stop it.
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO/labs/ch05"
LOG=$(mktemp)
t=$(now)
if curl -sf -o /dev/null http://127.0.0.1:8000/list-apps; then echo "port 8000 is in use: stop the other adk web first" >&2; exit 1; fi
"$PYBIN" -m google.adk.cli web --host 127.0.0.1 --port 8000 --no-reload . > "$LOG" 2>&1 &
PID=$!
trap 'kill $PID 2>/dev/null || true; rm -f "$LOG"' EXIT
for _ in $(seq 1 60); do curl -sf -o /dev/null http://127.0.0.1:8000/list-apps && break; sleep 1; done
echo "adk web answering after $(( $(now) - t )) s; apps: $(curl -s http://127.0.0.1:8000/list-apps)"
S=$(curl -s -X POST http://127.0.0.1:8000/apps/repairs_line/users/tenant-1/sessions -H 'content-type: application/json' -d '{}' |
    python3 -c 'import json, sys; print(json.load(sys.stdin)["id"])')
echo "session ${S:0:8}..."
t=$(now)
curl -s -X POST http://127.0.0.1:8000/run -H 'content-type: application/json' -d "{\"appName\": \"repairs_line\",
  \"userId\": \"tenant-1\", \"sessionId\": \"$S\", \"newMessage\": {\"role\": \"user\", \"parts\": [{\"text\":
  \"Hello, 16 Example Road AB1 2CD, the kitchen tap drips all the time.\"}]}}" |
  python3 -c '
import json, sys
for ev in json.load(sys.stdin):
    for p in ev.get("content", {}).get("parts", []):
        if "functionCall" in p: print("   ", ev["author"], "call", p["functionCall"]["name"], p["functionCall"]["args"])
        if "functionResponse" in p: print("   ", ev["author"], "result", p["functionResponse"]["response"])
        if p.get("text"): print("   ", ev["author"], "says:", p["text"].strip()[:300])'
echo "POST /run answered in $(( $(now) - t )) s (the JSON keys are camelCase: functionCall, functionResponse)"
kill $PID; wait $PID 2>/dev/null || true
echo "adk web stopped"
