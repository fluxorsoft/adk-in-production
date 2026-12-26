"""Step 4, gate: a candidate runs against the WHOLE eval set and the held-out set, next to the current version.

  python -m improve.gate baseline          the current instruction and rubrics (once per cycle)
  python -m improve.gate <proposal id>     the candidate

Whole set: evals/hitl.evalset.json (chapter 20) + evals/loop.evalset.json (cases made from records). Held-out:
evals/heldout.evalset.json, never shown to the proposer. Judged with evals/gate.config.json (rubric judge on the free
tier, plus the deterministic cites_when_expected and no_fake_citation). A candidate passes only if:
  1. it passes the case made from its own record;
  2. no case the current version passes fails with the candidate (whole set AND held-out).
One sample per case on the free tier: a pass is evidence, not proof; the person approving sees the detail.
Needs the policies in pgvector (bash labs/ch15/run.sh).
"""
from __future__ import annotations

import glob
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from improve.capture import now
from wrenfield import settings

ROOT = Path(__file__).resolve().parents[1]
RESULTS = settings.WORK / "improve" / "gate"
PROPOSALS = ROOT / "improve" / "proposals.jsonl"
GATES = ROOT / "improve" / "gates.jsonl"
CANDIDATES = settings.WORK / "improve" / "candidates"
SETS = {"whole": ["evals/hitl.evalset.json", "evals/loop.evalset.json"], "heldout": ["evals/heldout.evalset.json"]}
ADK = str(Path(sys.executable).parent / "adk")


def run_set(evalset: str, config: str, env: dict) -> dict[str, bool]:
    before = set(glob.glob(str(ROOT / "evals/policy_agent/.adk/eval_history/*.json")))
    t = time.time()
    subprocess.run([ADK, "eval", "evals/policy_agent", evalset, "--config_file_path", config, "--log_level", "error"],
                   cwd=ROOT, env=env, capture_output=True, text=True, timeout=900)
    new = sorted(set(glob.glob(str(ROOT / "evals/policy_agent/.adk/eval_history/*.json"))) - before,
                 key=os.path.getmtime)
    if not new:
        raise RuntimeError(f"adk eval wrote no result for {evalset}")
    d = json.loads(Path(new[-1]).read_text(encoding="utf-8"))
    d = json.loads(d) if isinstance(d, str) else d
    out = {}
    for c in d["eval_case_results"]:
        out[c["eval_id"]] = c["final_eval_status"] in (1, "PASSED")
        bad = [f"{m['metric_name']} {m.get('score')}" for m in c["overall_eval_metric_results"]
               if m.get("eval_status") in (2, "FAILED")]
        detail = f"  ({', '.join(bad)})" if bad else ""
        print(f"    {'pass' if out[c['eval_id']] else 'FAIL'}  {c['eval_id']}{detail}")
    print(f"    ({time.time() - t:.0f} s)")
    return out


def run_all(label: str, env: dict, config: str) -> dict[str, dict[str, bool]]:
    res = {}
    for name, sets in SETS.items():
        print(f"  {label}, {name} set:")
        res[name] = {}
        for s in sets:
            res[name].update(run_set(s, config, env))
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{label}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    return res


def main() -> None:
    target = sys.argv[1]
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    if target == "baseline":
        run_all("baseline", env, "evals/gate.config.json")
        return
    prop = next(json.loads(x) for x in PROPOSALS.read_text(encoding="utf-8").splitlines()
                if x and json.loads(x)["id"] == target)
    if prop["status"] != "proposed":
        print(f"  {target}: {prop['status']}; nothing to gate")
        return
    cand = CANDIDATES / target / prop["path"]
    config = "evals/gate.config.json"
    if prop["path"].endswith(".txt"):
        env["WRENFIELD_POLICY_INSTRUCTION"] = str(cand)
    else:
        config = str(cand)
    base = json.loads((RESULTS / "baseline.json").read_text(encoding="utf-8"))
    res = run_all(target, env, config)
    own = "loop_" + prop["record"].replace("-", "_")
    reasons = []
    if not res["whole"].get(own, False):
        reasons.append(f"its own case {own} still fails")
    for name in SETS:
        for case, ok in base[name].items():
            if ok and not res[name].get(case, False):
                reasons.append(f"regression in the {name} set: {case}")
    verdict = "passed" if not reasons else "failed"
    entry = {"proposal": target, "gated_at": now(), "verdict": verdict, "reasons": reasons,
             "whole": f"{sum(res['whole'].values())}/{len(res['whole'])} (baseline "
                      f"{sum(base['whole'].values())}/{len(base['whole'])})",
             "heldout": f"{sum(res['heldout'].values())}/{len(res['heldout'])} (baseline "
                        f"{sum(base['heldout'].values())}/{len(base['heldout'])})"}
    with GATES.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"  GATE {verdict.upper()}: whole {entry['whole']}, held-out {entry['heldout']}"
          + (f"; {'; '.join(reasons)}" if reasons else ""))


if __name__ == "__main__":
    main()
