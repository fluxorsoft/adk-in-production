#!/usr/bin/env bash
# Chapter 18, audit and governance: an audit record per decision, from the session events in PostgreSQL.
# Needs the sessions from chapters 7 and 12 (run those first).
# Run from the repo root: bash labs/ch18/run.sh 2>&1 | tee labs/ch18/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch18/audit.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
