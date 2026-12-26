#!/usr/bin/env bash
# Chapter 7, sessions and state in PostgreSQL: state scopes, and a pause that survives the process ending.
# Run from the repo root: bash labs/ch07/run.sh 2>&1 | tee labs/ch07/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
psql_() { dc exec -T postgres psql -U wrenfield -d repairs -P pager=off "$@"; }

say "1. state scopes: session, user:, app:, temp: (no model call)"
py labs/ch07/state.py scopes 2>&1 | grep -v "EXPERIMENTAL\|^  check()"

say "2. what ADK made in PostgreSQL"
psql_ -c "\dt"
psql_ -c "SELECT app_name, user_id, state FROM user_states WHERE app_name = 'repairs_line';"
psql_ -c "SELECT app_name, state FROM app_states WHERE app_name = 'repairs_line';"

say "3. a pause for a person, then the process ends"
OUT=$(py labs/ch07/state.py start 2>&1 | grep -v "EXPERIMENTAL\|^  check()")
echo "$OUT"
SID=$(echo "$OUT" | awk '/session /{print $2; exit}')

say "4. restart: the Postgres container too, to show nothing lived in memory"
dc restart postgres >/dev/null
for _ in $(seq 1 30); do [ "$(docker inspect -f '{{.State.Health.Status}}' wrenfield-postgres-1)" = healthy ] && break; sleep 1; done
echo "postgres restarted; the pause is a row of events:"
psql_ -tAc "SELECT count(*) || ' events in session ${SID:0:8}...' FROM events WHERE session_id = '$SID';"

say "5. a NEW process answers yes"
py labs/ch07/state.py answer "$SID" yes 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
