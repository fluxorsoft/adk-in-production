#!/usr/bin/env bash
# Chapter 12, the human in the loop: approve, reject and time-out, each answered by a NEW process, sessions in
# PostgreSQL; the safe default when nobody answers; and a pause the client fails to find.
# Run from the repo root: bash labs/ch12/run.sh 2>&1 | tee labs/ch12/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
mkdir -p out
q() { grep -v "EXPERIMENTAL\|^  check()"; }
start() { py labs/ch12/signoff.py start "$1" 2>&1 | q > out/ch12-start.txt; cat out/ch12-start.txt >&2; awk '/session /{print $2; exit}' out/ch12-start.txt; }
dc exec -T postgres psql -U wrenfield -d repairs -qc "DELETE FROM events WHERE app_name='triage'; DELETE FROM sessions WHERE app_name='triage';" >/dev/null

say "A. gas smell: the surveyor APPROVES (a new process)"
A=$(start "Strong smell of gas and a hissing sound by the meter at 14 Example Road.") 2>&1
say "B. mould, a child with asthma: the surveyor REJECTS"
B=$(start "Black mould spreading in the bedroom at 16 Example Road, my son has asthma.") 2>&1
say "C. a loose cupboard hinge: routine, no person needed"
C=$(start "A kitchen cupboard hinge is loose at 14 Example Road.") 2>&1
say "D. water coming through a light fitting: NOBODY answers"
D=$(start "Water is dripping through the light fitting in the hall at 16 Example Road.") 2>&1

say "the surveyor's inbox, read from the API's JSON (camelCase keys)"
py labs/ch12/signoff.py inbox naive 2>&1 | q
py labs/ch12/signoff.py inbox fixed 2>&1 | q

say "answers, each from a new process"
py labs/ch12/signoff.py answer "$A" approve surveyor-07 2>&1 | q
py labs/ch12/signoff.py answer "$B" reject surveyor-07 2>&1 | q

say "the sweeper, limit 20 s: too early, then after the limit"
py labs/ch12/signoff.py sweep 20 2>&1 | q
sleep 22
py labs/ch12/signoff.py sweep 20 2>&1 | q

say "where every job stands"
for x in "A:$A" "B:$B" "C:$C" "D:$D"; do echo "  ${x%%:*}"; py labs/ch12/signoff.py show "${x#*:}" 2>&1 | q | grep -v tokens; done
