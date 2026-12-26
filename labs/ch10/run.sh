#!/usr/bin/env bash
# Chapter 10, graph workflows: nodes, edges, routes, state binding, a join; then an agent node in the graph.
# Run from the repo root: bash labs/ch10/run.sh 2>&1 | tee labs/ch10/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
py labs/ch10/graph.py 2>&1 | grep -v "EXPERIMENTAL\|^  check()"
