"""Print the newest `adk eval` result for an eval set: each case, each rubric's score, and for anything below
1.0 the judge's reason and what the agent actually said."""
import json
import sys
from pathlib import Path

STATUS = {1: "PASSED", 2: "FAILED", 3: "NOT EVALUATED"}


def says(inv):
    parts = ((inv or {}).get("final_response") or {}).get("parts") or []
    return " ".join(p.get("text") or "" for p in parts).strip().replace("\n", " ")


def main(set_id):
    files = [p for p in Path("evals").rglob("*.evalset_result.json") if f"_{set_id}_" in p.name]
    if not files:
        print(f"  no results for {set_id}")
        return
    d = json.loads(max(files, key=lambda p: p.stat().st_mtime).read_text())
    d = json.loads(d) if isinstance(d, str) else d
    passed = 0
    for c in d["eval_case_results"]:
        st = STATUS.get(c["final_eval_status"], c["final_eval_status"])
        passed += st == "PASSED"
        print(f"  {c['eval_id']}: {st}")
        for m in c["overall_eval_metric_results"]:
            rs = (m.get("details") or {}).get("rubric_scores") or []
            scores = ", ".join(f"{r['rubric_id']} {r['score']}" for r in rs)
            print(f"      {m['metric_name']}: {m['score']} (threshold {m['threshold']})  {scores}")
        for i, per in enumerate(c["eval_metric_result_per_invocation"], 1):
            user = " ".join(p.get("text") or "" for p in (per["actual_invocation"].get("user_content") or {})
                            .get("parts") or []).strip()
            print(f"      turn {i} tenant: {user[:160]}")
            print(f"      turn {i} agent:  {says(per['actual_invocation'])[:300]}")
            for m in per["eval_metric_results"]:
                for r in (m.get("details") or {}).get("rubric_scores") or []:
                    if r.get("score") is not None and r["score"] < 1.0:
                        print(f"        judge, {r['rubric_id']} {r['score']}: {(r.get('rationale') or '')[:400]}")
    print(f"  {set_id}: {passed} of {len(d['eval_case_results'])} passed")


main(sys.argv[1])
