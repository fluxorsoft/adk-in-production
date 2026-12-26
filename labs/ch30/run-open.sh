#!/usr/bin/env bash
# Chapter 30, the open path: one damp and mould report at 16 Example Road, from the tenant's message to the surveyor's
# signed-off close. Gemini API free tier, PostgreSQL, pgvector, the guard plugin, Jaeger. Each step a new process.
# Needs the stack (scripts/up.sh) and the policies (bash labs/ch15/run.sh). About 2 minutes.
# Run from the repo root: bash labs/ch30/run-open.sh 2>&1 | tee labs/ch30/my-open.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
q() { grep -v "EXPERIMENTAL\|^  check()\|UserWarning\|warnings.warn" || true; }
rm -f out/e2e-open.json
dc exec -T postgres psql -U wrenfield -d repairs -qc "DROP TABLE IF EXISTS tenant_memories;" >/dev/null
t0=$(now)
say "1. last month: the first report (memory needs something to find)"
py labs/ch30/e2e.py open earlier 2>&1 | q
say "2. today: the mould has come back (guard, memory, a call handler confirms, triage to the surveyor's pause)"
py labs/ch30/e2e.py open call 2>&1 | q
say "3. the tenant asks a policy question"
py labs/ch30/e2e.py open policy 2>&1 | q
say "4. the surveyor inspects, then signs off from their own screen (a new process)"
sleep 5
py labs/ch30/e2e.py open signoff 2>&1 | q
say "5. the audit trail, from the sessions"
py labs/ch30/e2e.py open audit 2>&1 | q
echo; echo "end to end: $(( $(now) - t0 )) s"
