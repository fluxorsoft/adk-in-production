#!/usr/bin/env bash
# Chapter 6, tools and confirmations: approve, reject, and a "no" that stays a no.
# Run from the repo root: bash labs/ch06/run.sh 2>&1 | tee labs/ch06/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
say "raise_repair needs a person's yes (FunctionTool(raise_repair, require_confirmation=True))"
py labs/ch06/confirm.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
