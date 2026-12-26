#!/usr/bin/env bash
# Chapter 29, the agent that gets better: one cycle of the safe improvement loop, on the open path and the free tier.
#   capture -> make a case -> propose -> gate (whole set + held-out) -> a person approves -> measure
# This script runs everything up to the decision. The decision is a person's: run improve.approve yourself
# (labs/ch29/README.md shows the commands), then python -m improve.measure.
# Needs postgres with the policies loaded (bash labs/ch15/run.sh) and a key. About 15 minutes on the free tier.
# Run from the repo root: bash labs/ch29/run.sh 2>&1 | tee labs/ch29/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
q() { grep -v "EXPERIMENTAL\|^  check()\|UserWarning\|warnings.warn" || true; }

say "1a. capture: the seed records, real faults from chapters 6 and 20"
py -m improve.capture seed 2>&1 | q
say "1b. capture, live: the capture plugin on the policy agent and the repairs line"
py labs/ch29/live_capture.py 2>&1 | q
py -m improve.capture list 2>&1 | q

say "2. make a case from every record (a script, not the proposer)"
py -m improve.make_case 2>&1 | q
py scripts/eval_gate.py 2>&1 | q | tail -4

say "3. the gate's baseline: the current instruction and rubrics, whole set and held-out"
py -m improve.gate baseline 2>&1 | q

say "4. propose: the proposer agent, one record at a time"
for rec in seed-fake-citation seed-empty-index-pass; do py -m improve.propose "$rec" 2>&1 | q; sleep 5; done

say "5. gate each proposal the guard let through"
for pid in $(py -m improve.ls ungated); do
  py -m improve.gate "$pid" 2>&1 | q
done

say "6. what the person sees (no decision yet)"
for pid in $(py -m improve.ls all); do
  py -m improve.approve "$pid" 2>&1 | q || true
done
