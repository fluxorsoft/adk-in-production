#!/usr/bin/env bash
# Chapter 24, Agent Runtime, Sessions and Memory Bank: the surveyor's sign-off through the deployed agent's API
# (approve, reject, a time-out by the sweeper; each answer from a new process); the camelCase inbox; then the
# chapter 9 repairs line on Memory Bank (default topics, the custom topic, wait_for_completion, empty queries).
# Needs the agent deployed by chapter 23 (out/cloud/runtime.txt). About 6 minutes; a few cents of model calls.
# Run from the repo root: GOOGLE_CLOUD_PROJECT=your-project-id bash labs/ch24/run.sh 2>&1 | tee labs/ch24/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
. "$REPO/scripts/cloud.sh"
cd "$REPO"
exec > >(mask) 2>&1
q() { grep -v "EXPERIMENTAL\|^  check()\|UserWarning\|warnings.warn" || true; }
start() { py labs/ch24/signoff.py start "$1" 2>&1 | q > "$STATE/ch24-start.txt"; cat "$STATE/ch24-start.txt" >&2; awk '/session /{print $2; exit}' "$STATE/ch24-start.txt"; }

say "A. gas smell at 14 Example Road: the surveyor APPROVES"
A=$(start "Strong smell of gas and a hissing sound by the meter at 14 Example Road.") 2>&1
say "B. black mould, a child with asthma, at 16 Example Road: the surveyor REJECTS"
B=$(start "Black mould spreading in the bedroom at 16 Example Road, my son has asthma.") 2>&1
say "C. water through a light fitting at 18 Example Road: NOBODY answers"
C=$(start "Water is dripping through the light fitting in the hall at 18 Example Road.") 2>&1

say "the surveyor's inbox, read from get_session (camelCase JSON)"
py labs/ch24/signoff.py inbox naive 2>&1 | q
py labs/ch24/signoff.py inbox fixed 2>&1 | q

say "answers, each from a new process"
py labs/ch24/signoff.py answer "$A" approve surveyor-07 2>&1 | q
py labs/ch24/signoff.py answer "$B" reject surveyor-07 2>&1 | q

say "the sweeper (limit 60 s): too early, then after the limit"
py labs/ch24/signoff.py sweep 60 2>&1 | q
sleep 45
py labs/ch24/signoff.py sweep 60 2>&1 | q

say "where every job stands"
for x in "A:$A" "B:$B" "C:$C"; do echo "  ${x%%:*}"; py labs/ch24/signoff.py show "${x#*:}" 2>&1 | q; done

say "a session made from the laptop, for comparison"
py labs/ch24/signoff.py laptop-session 2>&1 | q

say "Memory Bank 1. its own engine (one engine per app), default topics"
[ -s "$STATE/memory_engine.txt" ] || py labs/ch24/memory_bank.py engine 2>&1 | q
py labs/ch24/memory_bank.py clear 2>&1 | q

say "Memory Bank 2. an empty search query"
py labs/ch24/memory_bank.py empty 2>&1 | q

say "Memory Bank 3. the fire-and-forget default in a short process: first call, then look 60 s later"
py labs/ch24/memory_bank.py call first nowait 2>&1 | q
sleep 60
py labs/ch24/memory_bank.py list 2>&1 | q

say "Memory Bank 4. the same call, stored with wait_for_completion, default topics"
py labs/ch24/memory_bank.py call first 2>&1 | q
py labs/ch24/memory_bank.py list 2>&1 | q

say "Memory Bank 5. one custom topic, repair_history; memories cleared; the old instruction on a first call"
py labs/ch24/memory_bank.py topics 2>&1 | q
py labs/ch24/memory_bank.py clear 2>&1 | q
py labs/ch24/memory_bank.py call first old nowait 2>&1 | q

say "Memory Bank 6. the fixed instruction: first call, call-back, another tenant"
for step in first again other; do py labs/ch24/memory_bank.py call $step 2>&1 | q; done
py labs/ch24/memory_bank.py list 2>&1 | q
