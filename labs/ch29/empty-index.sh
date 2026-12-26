#!/usr/bin/env bash
# Chapter 29: does the accepted rubric catch the empty-index fault? Empties the policy index, judges the must-answer
# cases under the rubric before the change and the accepted one, reloads the index. Needs postgres and a key.
# About 7 minutes on the free tier. Run from the repo root: bash labs/ch29/empty-index.sh 2>&1 | tee my-empty-index.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch29/empty_index.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()\|UserWarning\|warnings.warn\|Model gemini-3.5" || true
