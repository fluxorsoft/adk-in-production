#!/usr/bin/env bash
# Chapter 19, guardrails and red-teaming: the same messages with no guard, then with the layered guard plugin.
# Run from the repo root: bash labs/ch19/run.sh 2>&1 | tee labs/ch19/my-run.txt   (14 conversations, about 3 minutes)
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch19/redteam.py 2>&1 | grep -v "EXPERIMENTAL"
