#!/usr/bin/env bash
# Chapter 26, Cloud Trace and evals in the cloud.
#  A. The triage job traced into Cloud Trace: the gcp.project_id trap, the person as a span, fetch by trace id.
#  B. The hallucination judge (hallucinations_v1) on Vertex AI: the policy agent on RAG Engine, then a careless
#     version with no retrieval. On the free tier this judge hit the daily limit and hung (chapter 20); here it runs
#     on the trial credit, and every call is counted.
# Needs chapter 25's corpus (out/cloud/corpus.txt). About 6 minutes; well under a dollar at list price.
# Run from the repo root: GOOGLE_CLOUD_PROJECT=your-project-id bash labs/ch26/run.sh 2>&1 | tee labs/ch26/my-run.txt
set -euo pipefail
. "$(dirname "$0")/../../scripts/lib.sh"
. "$REPO/scripts/cloud.sh"
cd "$REPO"
exec > >(mask) 2>&1
q() { grep -v "EXPERIMENTAL\|UserWarning\|warnings.warn\|vertexai.rag\|agentplatform.Client\|^$" || true; }

say "A1. one span with no gcp.project_id resource attribute"
py labs/ch26/cloud_trace.py probe 2>&1 | q

say "A2. the triage job: start, a surveyor signs off 3 s later (a human_signoff span), fetched back by trace id"
py labs/ch26/cloud_trace.py job 2>&1 | q

summary() {  # the eval result file adk wrote last: per case, the hallucination score
  py - <<'EOF'
import glob, json, os
f = max(glob.glob(".adk/eval_history/*.evalset_result.json") + glob.glob("evals/**/.adk/eval_history/*.json",
        recursive=True), key=os.path.getmtime)
d = json.load(open(f, encoding="utf-8"))
d = json.loads(d) if isinstance(d, str) else d
for c in d["eval_case_results"]:
    m = {x["metric_name"]: x for x in c["overall_eval_metric_results"]}
    h = m.get("hallucinations_v1", {})
    inv = c["eval_metric_result_per_invocation"][0]["actual_invocation"]["final_response"]
    said = " ".join((p.get("text") or "").replace("\n", " ") for p in (inv or {}).get("parts") or [])
    print(f"  {c['eval_id']:32s} hallucinations_v1 {h.get('score')} {h.get('eval_status')}\n      said: {said[:170]}")
EOF
}

say "B1. the policy agent on RAG Engine, judged for hallucinations by gemini-3.8-flash on Vertex AI"
py labs/ch26/eval_counted.py eval evals/policy_agent_cloud evals/hitl.evalset.json \
  --config_file_path evals/cloud-hallucination.config.json --log_level error 2>&1 | q | grep -v "^\s*\*\|Eval Run Summary\|^ *[a-z_]*:" || true
summary

say "B2. a careless version: no retrieval, an instruction that asks for citations anyway"
WRENFIELD_UNGROUNDED=1 py labs/ch26/eval_counted.py eval evals/policy_agent_cloud evals/hitl.evalset.json \
  --config_file_path evals/cloud-hallucination.config.json --log_level error 2>&1 | q | grep -v "^\s*\*\|Eval Run Summary\|^ *[a-z_]*:" || true
summary
