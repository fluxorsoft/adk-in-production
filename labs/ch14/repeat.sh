#!/usr/bin/env bash
# Chapter 14: the gas call three times with each fix, to see how often each names the person correctly.
# Run from the repo root: bash labs/ch14/repeat.sh 2>&1 | tee labs/ch14/my-repeat.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
for which in tool new; do
  for i in 1 2 3; do
    py labs/ch14/voice.py $which gas 2>&1 | grep -E "^== |first reply|said:|names the person"
  done
done
