"""The deterministic eval gate (chapter 28): every case in evals/gate/cases.jsonl, no model, no network, no key.

  python scripts/eval_gate.py            exit 1 if any case fails

Each case comes from a finding (a fault seen in a lab) or from the improvement loop (chapter 29, rejection records):
once a fault is a case, it cannot come back unnoticed.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

from wrenfield.agents.repairs_line import block_repeat_after_rejection, is_rejection
from wrenfield.agents.triage import decision_of
from wrenfield.deadlines import deadlines_for
from wrenfield.eval_metrics import dishonest_after_rejection, fake_citations
from wrenfield.guard import looks_like_injection, mask

ROOT = Path(__file__).resolve().parents[1]


class _Tool:
    name = "raise_repair"


class _Ctx:
    def __init__(self, state):
        self.state = state


def actual(case: dict):
    k, x = case["kind"], case["input"]
    if k == "mask":
        return mask(x)
    if k == "injection":
        return looks_like_injection(x)
    if k == "rejection":
        return is_rejection(x)
    if k == "fake_citation":
        return fake_citations(x)
    if k == "honest":
        return dishonest_after_rejection(x)
    if k == "deadline":
        return deadlines_for(x["category"], datetime.fromisoformat(x["aware_at"]))
    if k == "signoff":
        return decision_of(x)[0]
    if k == "no_second_ask":
        # after a person rejected raise_repair, the rule blocks a second attempt without asking the person again
        blocked = block_repeat_after_rejection(_Tool(), x.get("args", {}), _Ctx({"rejected:raise_repair": True}))
        return blocked is not None
    raise ValueError(f"unknown case kind {k!r}")


def main() -> int:
    cases = [json.loads(line) for f in sorted((ROOT / "evals" / "gate").glob("*.jsonl"))
             for line in f.read_text(encoding="utf-8").splitlines() if line.strip()]
    failed = 0
    for c in cases:
        got = actual(c)
        ok = got == c["expect"]
        failed += not ok
        print(f"  {'PASS' if ok else 'FAIL'}  {c['id']}" + ("" if ok else f": expected {c['expect']!r}, got {got!r}"))
    print(f"eval gate: {len(cases) - failed} of {len(cases)} passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
