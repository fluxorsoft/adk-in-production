#!/usr/bin/env bash
# Chapter 28, the kill switch: on mid-conversation, the hand-over, off again. Free tier, no services needed.
# About 30 seconds, 4 to 6 model calls. Run from the repo root: bash labs/ch28/run.sh 2>&1 | tee labs/ch28/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch28/killswitch.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()\|UserWarning\|warnings.warn" || true
