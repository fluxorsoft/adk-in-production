#!/usr/bin/env bash
# Chapter 11, the triage graph with legal deadlines in state.
# Run from the repo root: bash labs/ch11/run.sh 2>&1 | tee labs/ch11/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch11/triage.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
