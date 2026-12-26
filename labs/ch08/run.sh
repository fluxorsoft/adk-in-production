#!/usr/bin/env bash
# Chapter 8, callbacks and plugins: the six points, and a plugin that guards every agent in the app.
# Run from the repo root: bash labs/ch08/run.sh 2>&1 | tee labs/ch08/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch08/callbacks.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
