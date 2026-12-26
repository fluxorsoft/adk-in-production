#!/usr/bin/env bash
# Chapter 22, cost: tokens per lab from the recorded outputs, the 429s met, and a day of calls at list prices.
# No model calls. Run from the repo root after the other labs: bash labs/ch22/run.sh
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch22/cost.py
