#!/usr/bin/env bash
# Chapter 16, deep research on Block C with parallel researchers; a surveyor reviews the findings.
# Run from the repo root: bash labs/ch16/run.sh 2>&1 | tee labs/ch16/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch16/research.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
