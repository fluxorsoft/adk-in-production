#!/usr/bin/env bash
# Chapter 15, answers with citations on pgvector: the embedding trap, the loader check, five questions.
# Run from the repo root: bash labs/ch15/run.sh 2>&1 | tee labs/ch15/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch15/policy_answers.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
