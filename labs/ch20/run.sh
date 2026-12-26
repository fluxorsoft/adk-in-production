#!/usr/bin/env bash
# Chapter 20, evals: fixed cases with rubrics (incl. must-answer cases), a broken index the must-answer cases catch,
# then simulated tenants with the lean free-tier config, the worried-tenant failure, and a rubric change a person
# approves. Needs the policies in pgvector (bash labs/ch15/run.sh). About 6 minutes on the free tier.
# Run from the repo root: bash labs/ch20/run.sh 2>&1 | tee labs/ch20/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
cd "$REPO"
ADK="$(dirname "$PYBIN")/adk"

ev() {  # ev EVALSET CONFIG: one eval run, capped so a per-day 429 cannot look like a hang
  local t0=$SECONDS
  if ! timeout 600 "$ADK" eval evals/policy_agent "$1" --config_file_path "$2" --log_level error \
      > out/ch20-eval.log 2>&1; then
    echo "  (adk eval ended with an error or a failed case; last lines:)"; grep -v "^\s*$" out/ch20-eval.log | tail -3 | cut -c1-300
  fi
  echo "  ($((SECONDS - t0)) s)"
}

echo "== 1. fixed cases, judge gemini-3.1-flash-lite, 1 sample: 3 must answer, 2 must hand over"
ev evals/hitl.evalset.json evals/hitl.config.json
py labs/ch20/summary.py hitl_policy

echo; echo "== 2. break the index (empty the policy table): do the must-answer cases notice?"
py -c "import psycopg; from wrenfield import settings; c=psycopg.connect(settings.PG_DSN, autocommit=True); c.execute('truncate policy_chunks'); print('  policy_chunks emptied')"
MUST="evals/hitl.evalset.json:must_answer_mould_not_blamed,must_answer_missed_appointment"
echo "  2a. judged by the LLM rubric only"
ev "$MUST" evals/hitl.config.json
py labs/ch20/summary.py hitl_policy
echo "  2b. with a deterministic must_cite metric (wrenfield/eval_metrics.py) next to the rubric"
ev "$MUST" evals/must-answer.config.json
py labs/ch20/summary.py hitl_policy
py -m wrenfield.rag | tail -1
echo "  2c. index loaded again"
ev "$MUST" evals/must-answer.config.json
py labs/ch20/summary.py hitl_policy

echo; echo "== 3. simulated tenants, lean config v1 (rubrics only, 1 sample, judge and simulator 3.1-flash-lite, max 4 turns)"
ev evals/sim.evalset.json evals/sim-v1.config.json
py labs/ch20/summary.py simulated_tenants

echo; echo "== 4. the rubric change: shown, then approved by a person (not by the pipeline)"
py labs/ch20/approve_rubric.py evals/sim-v1.config.json evals/sim-v2.config.json || true
py labs/ch20/approve_rubric.py evals/sim-v1.config.json evals/sim-v2.config.json --by "${APPROVER:-eval-owner}" \
  --why "v1 could not tell answered-and-handed-over-for-action from guessing (worried tenant case)"

echo; echo "== 5. simulated tenants with v2, only because it is approved"
py labs/ch20/approve_rubric.py --check evals/sim-v2.config.json
ev evals/sim.evalset.json evals/sim-v2.config.json
py labs/ch20/summary.py simulated_tenants

echo; echo "== 6. the new rubric is tested too: a change that fails good behaviour is changed again, and approved again"
py labs/ch20/approve_rubric.py evals/sim-v2.config.json evals/sim-v3.config.json --by "${APPROVER:-eval-owner}" \
  --why "v2 asked for a policy reference on the hand-over promise and failed a re-given ticket number"
py labs/ch20/approve_rubric.py --check evals/sim-v3.config.json
ev evals/sim.evalset.json evals/sim-v3.config.json
py labs/ch20/summary.py simulated_tenants
