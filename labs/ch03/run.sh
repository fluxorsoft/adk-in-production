#!/usr/bin/env bash
# Chapter 3, ADK from zero: one agent, one tool, one turn, every event printed.
# Run from the repo root: bash labs/ch03/run.sh 2>&1 | tee labs/ch03/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
say "one turn, every event"
py labs/ch03/hello.py
