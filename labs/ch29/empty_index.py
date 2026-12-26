"""Chapter 29: does the accepted rubric (prop-6890cf) catch the empty-index fault it was accepted for?

  bash labs/ch29/empty-index.sh   (lib.sh puts the repo on PYTHONPATH)

The policy index is emptied (the table stays, with no rows), then the must-answer cases are judged twice: under the
rubric text before the change (taken from git) and under the accepted one. The deterministic cites_when_expected
metric is shown apart, because the question is what the RUBRIC judge does. The index is reloaded at the end.
"""
import os
import subprocess
import sys
from pathlib import Path

import psycopg

from improve.gate import _adk_eval
from wrenfield import rag, settings

ROOT = Path(__file__).resolve().parents[2]
BEFORE_COMMIT = "dbc2da3"   # evals/gate.config.json just before prop-6890cf was accepted
CASES = ["evals/hitl.evalset.json:gas_safety_first,must_answer_mould_not_blamed,must_answer_missed_appointment",
         "evals/loop.evalset.json:loop_seed_empty_index_pass"]
RUBRIC = "rubric_based_final_response_quality_v1"


def rows() -> int:
    with psycopg.connect(settings.PG_DSN) as c:
        return c.execute("SELECT count(*) FROM policy_chunks").fetchone()[0]


def judged(label: str, config: str) -> None:
    print(f"\n=== {label}")
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    for cases in CASES:
        for c in _adk_eval(cases, config, env):
            m = {x["metric_name"]: x for x in c["overall_eval_metric_results"]}
            if not m:
                print(f"  {c['eval_id']:32s} NO RESULT (the model call failed)")
                continue
            inv = c["eval_metric_result_per_invocation"][0]["actual_invocation"]["final_response"] or {}
            said = " ".join((p.get("text") or "").replace("\n", " ") for p in inv.get("parts") or [])
            r, cite = m.get(RUBRIC, {}), m.get("cites_when_expected", {})
            print(f"  {c['eval_id']:32s} rubric judge {r.get('score')} "
                  f"({'PASS' if r.get('eval_status') in (1, 'PASSED') else 'FAIL'}); "
                  f"cites_when_expected {cite.get('score')}\n      said: {said[:200]}")


def main() -> None:
    before = ROOT / "out" / "gate.config.before-prop-6890cf.json"
    before.parent.mkdir(exist_ok=True)
    before.write_text(subprocess.run(["git", "show", f"{BEFORE_COMMIT}:evals/gate.config.json"], cwd=ROOT,
                                     capture_output=True, text=True, check=True).stdout, encoding="utf-8")
    print(f"  passages in the index before: {rows()}")
    with psycopg.connect(settings.PG_DSN) as c:
        c.execute("TRUNCATE policy_chunks")
    print(f"  index emptied: {rows()} passages")
    try:
        judged("A. the rubric BEFORE the change (answers_when_covered, as it was)", str(before))
        judged("B. the ACCEPTED rubric (prop-6890cf)", "evals/gate.config.json")
    finally:
        print(f"\n  index reloaded: {rag.load()} passages")


if __name__ == "__main__":
    sys.exit(main())
