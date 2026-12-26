#!/usr/bin/env bash
# Chapter 9, memory: SQLite keyword memory, then pgvector memory by meaning; three calls, three processes each.
# Run from the repo root: bash labs/ch09/run.sh 2>&1 | tee labs/ch09/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
q() { grep -v "EXPERIMENTAL\|^  check()"; }
rm -f out/memory.db
dc exec -T postgres psql -U wrenfield -d repairs -qc "DROP TABLE IF EXISTS tenant_memories;"

say "1. the old instruction, a first call with no memory: does the agent claim an earlier report?"
py labs/ch09/memory.py sqlite first old 2>&1 | q
rm -f out/memory.db

say "2. SqliteMemoryService (keyword), the fixed instruction: first call, call-back, another tenant"
for step in first again other; do py labs/ch09/memory.py sqlite $step 2>&1 | q; done

say "3. PgVectorMemoryService (meaning, repair facts only): the same three calls"
for step in first again other; do py labs/ch09/memory.py pg $step 2>&1 | q; done

say "4. empty queries and what each service keeps"
py labs/ch09/probe.py 2>&1 | q
