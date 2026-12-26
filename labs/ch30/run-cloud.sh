#!/usr/bin/env bash
# Chapter 30, the Google Cloud path: the same report, now with Vertex AI, the triage graph on Agent Runtime (managed
# Sessions), Memory Bank, RAG Engine, the local guard then Model Armor, and Cloud Trace. Each step a new process.
# Needs chapters 23 to 25 run first (engine, memory engine, corpus, Model Armor template). About 3 minutes.
# Run from the repo root: GOOGLE_CLOUD_PROJECT=your-project-id bash labs/ch30/run-cloud.sh 2>&1 | tee labs/ch30/my-cloud.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
. "$REPO/scripts/cloud.sh"
cd "$REPO"
exec > >(mask) 2>&1
q() { grep -v "EXPERIMENTAL\|^  check()\|UserWarning\|warnings.warn\|vertexai.rag\|agentplatform.Client" || true; }
rm -f out/e2e-cloud.json
py labs/ch24/memory_bank.py clear 2>&1 | q >/dev/null || true
t0=$(now)
say "1. last month: the first report (Memory Bank needs something to find)"
py labs/ch30/e2e.py cloud earlier 2>&1 | q
say "2. today: the mould has come back (guard, Model Armor, Memory Bank, a call handler confirms, Agent Runtime)"
py labs/ch30/e2e.py cloud call 2>&1 | q
say "3. the tenant asks a policy question (RAG Engine)"
py labs/ch30/e2e.py cloud policy 2>&1 | q
say "4. the surveyor inspects, then signs off from their own screen (a new process, through the deployed API)"
sleep 5
py labs/ch30/e2e.py cloud signoff 2>&1 | q
say "5. the audit trail, from the managed sessions"
py labs/ch30/e2e.py cloud audit 2>&1 | q
echo; echo "end to end: $(( $(now) - t0 )) s"
