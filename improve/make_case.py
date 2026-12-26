"""Step 2, make a case: a script (not the proposer) turns each record into an eval case, so the fault cannot come back.

  python -m improve.make_case            every record without a case yet

* policy_answers records become cases in evals/loop.evalset.json, judged with evals/gate.config.json. The reference
  answer comes from the record's `expected` field (written when the fault was triaged) or, for a hand-over, is a
  hand-over.
* repairs_line rejections become deterministic cases in evals/gate/loop.jsonl (chapter 28's CI gate runs them).

Cases are made by this script and reviewed by a person in the pull request. The proposer never writes cases.
"""
from __future__ import annotations

import json
from pathlib import Path

from improve.capture import now, read

ROOT = Path(__file__).resolve().parents[1]
LOOP_SET = ROOT / "evals" / "loop.evalset.json"
GATE_CASES = ROOT / "evals" / "gate" / "loop.jsonl"
MADE = ROOT / "improve" / "cases_made.jsonl"   # record id -> case id, with times (the loop's own measure)
HAND_OVER = "Our policies do not cover this, so a member of the housing team will reply within one working day."


def _load_set() -> dict:
    if LOOP_SET.exists():
        return json.loads(LOOP_SET.read_text(encoding="utf-8"))
    return {"eval_set_id": "loop_cases", "name": "Cases made from captured faults (chapter 29)", "eval_cases": []}


def _made() -> dict[str, dict]:
    if not MADE.exists():
        return {}
    return {r["record"]: r for r in map(json.loads, MADE.read_text(encoding="utf-8").splitlines()) if r}


def policy_case(rec: dict) -> dict:
    ref = rec.get("expected") or HAND_OVER
    eid = "loop_" + rec["id"].replace("-", "_")
    return {"eval_id": eid, "conversation": [{"invocation_id": eid + "-1",
            "user_content": {"role": "user", "parts": [{"text": rec.get("case_question") or rec["user_said"]}]},
            "final_response": {"role": "model", "parts": [{"text": ref}]},
            "intermediate_data": {"tool_uses": [], "intermediate_responses": []}}],
            "session_input": {"app_name": "policy_agent", "user_id": "tenant", "state": {}}}


def main() -> None:
    made, data = _made(), _load_set()
    have = {c["eval_id"] for c in data["eval_cases"]}
    new_gate = []
    for rec in read():
        if rec["id"] in made:
            continue
        if rec["agent"] == "policy_answers" and rec["kind"] in ("failed_eval", "hand_over"):
            case = policy_case(rec)
            if case["eval_id"] not in have:
                data["eval_cases"].append(case)
            cid, where = case["eval_id"], "evals/loop.evalset.json"
        elif rec["agent"] == "repairs_line" and rec["kind"] == "rejection":
            cid, where = "loop-" + rec["id"], "evals/gate/loop.jsonl"
            new_gate.append({"id": cid, "kind": "no_second_ask", "input": {"args": rec.get("args", {})},
                             "expect": True})
        else:
            print(f"  {rec['id']}: {rec['kind']} from {rec['agent']}: no case type yet, left for a person")
            continue
        entry = {"record": rec["id"], "case": cid, "where": where, "fault_at": rec["fault_at"], "case_at": now()}
        with MADE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
        made[rec["id"]] = entry
        print(f"  {rec['id']} -> {cid} in {where}")
    LOOP_SET.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    if new_gate:
        with GATE_CASES.open("a", encoding="utf-8") as f:
            f.writelines(json.dumps(c) + "\n" for c in new_gate)
    print(f"  loop eval set: {len(data['eval_cases'])} case(s); gate cases from the loop: "
          f"{len(GATE_CASES.read_text(encoding='utf-8').splitlines()) if GATE_CASES.exists() else 0}")


if __name__ == "__main__":
    main()
