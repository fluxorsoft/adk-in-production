#!/usr/bin/env bash
# Chapter 21, one trace per call: OpenTelemetry into Jaeger. A paused job gives two traces that share
# gen_ai.conversation.id; the person appears only when you add a human_signoff span. Open http://127.0.0.1:16686
# (through your ssh tunnel on a VM) and search by the tag to see the same thing.
# Run from the repo root: bash labs/ch21/run.sh 2>&1 | tee labs/ch21/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
mkdir -p out
q() { grep -v "EXPERIMENTAL\|^  check()"; }
start() { py labs/ch21/traces.py start "$1" 2>&1 | q > out/ch21-start.txt; cat out/ch21-start.txt >&2; awk '/session /{print $2; exit}' out/ch21-start.txt; }

say "A. gas smell: start (process 1), the surveyor approves 3 s later (process 2), with a human_signoff span"
A=$(start "Strong smell of gas by the meter at 14 Example Road.") 2>&1
sleep 3
py labs/ch21/traces.py answer "$A" approve surveyor-07 2>&1 | q
py labs/ch21/traces.py show "$A" 2>&1 | q

say "B. the same job, answered with no span for the person"
B=$(start "Exposed live wires hanging from the bathroom ceiling at 16 Example Road.") 2>&1
sleep 3
py labs/ch21/traces.py answer "$B" approve surveyor-07 --no-span 2>&1 | q
py labs/ch21/traces.py show "$B" 2>&1 | q
