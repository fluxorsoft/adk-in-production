"""Step 6, measure the loop itself: how many proposals were accepted, how long a fault took to become a test, and how
long until a change a person accepted.

  python -m improve.measure
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _lines(name: str) -> list[dict]:
    p = ROOT / "improve" / name
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x] if p.exists() else []


def _hours(a: str, b: str) -> float:
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 3600


def main() -> None:
    made, props, gates, approvals = (_lines(n) for n in ("cases_made.jsonl", "proposals.jsonl", "gates.jsonl",
                                                         "approvals.jsonl"))
    refused = [p for p in props if p["status"] != "proposed"]
    gate_of = {g["proposal"]: g for g in gates}
    passed = [p for p in props if gate_of.get(p["id"], {}).get("verdict") == "passed"]
    accepted = [a for a in approvals if a["decision"] == "accepted"]
    print(f"  records turned into cases: {len(made)}")
    for m in made:
        print(f"    {m['record']:28s} fault to test {_hours(m['fault_at'], m['case_at']):5.1f} h  ({m['case']})")
    print(f"  proposals: {len(props)}; refused by the guard {len(refused)}; gated {len(gate_of)}; passed the gate "
          f"{len(passed)}; decided by a person {len(approvals)}")
    print(f"  acceptance rate: {len(accepted)} of {len(props)} proposals "
          f"({100 * len(accepted) / len(props):.0f} %)" if props else "  acceptance rate: no proposals yet")
    fault_at = {m["record"]: m["fault_at"] for m in made}
    for a in approvals:
        when = f"fault to decision {_hours(fault_at[a['record']], a['at']):.1f} h" if a["record"] in fault_at else ""
        print(f"    {a['proposal']} {a['decision']:8s} by {a['by']}: {when}; {a['why'][:110]}")


if __name__ == "__main__":
    main()
