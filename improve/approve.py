"""Step 5, approve: a person decides. Nothing is applied without an explicit, named decision.

  python -m improve.approve <proposal id>                                   show the change and its gate result
  python -m improve.approve <proposal id> --by NAME --accept --why "..."    apply it (gate must have passed)
  python -m improve.approve <proposal id> --by NAME --reject --why "..."    record a rejection

An accepted change is written to the real file only here, after the guard checks it again and its sha256 matches the
candidate the gate ran. The decision (who, when, why, sha256) goes to improve/approvals.jsonl; commit it with the
change, so the history shows who approved what.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import json
from pathlib import Path

from improve.capture import now
from improve.guard import check_change
from wrenfield import settings

ROOT = Path(__file__).resolve().parents[1]
APPROVALS = ROOT / "improve" / "approvals.jsonl"
CANDIDATES = settings.WORK / "improve" / "candidates"


def _lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x] if path.exists() else []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("proposal")
    ap.add_argument("--by")
    ap.add_argument("--why", default="")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--accept", action="store_true")
    g.add_argument("--reject", action="store_true")
    a = ap.parse_args()
    prop = next(p for p in _lines(ROOT / "improve" / "proposals.jsonl") if p["id"] == a.proposal)
    gate = next((x for x in reversed(_lines(ROOT / "improve" / "gates.jsonl")) if x["proposal"] == a.proposal), None)
    print(f"  {prop['id']} for {prop['record']}: {prop['kind']} {prop.get('rubric_id', '')}; {prop['status']}")
    print(f"  why (the proposer): {prop['why']}")
    if prop["status"] != "proposed":
        print(f"  refused before the gate: {prop.get('reason')}")
        return 1
    cand = (CANDIDATES / prop["id"] / prop["path"]).read_text(encoding="utf-8")
    real = ROOT / prop["path"]
    old = real.read_text(encoding="utf-8")
    for line in difflib.unified_diff(old.splitlines(), cand.splitlines(), "current", "proposed", lineterm="", n=0):
        print(f"    {line[:240]}")
    if gate:
        why = "; " + "; ".join(gate["reasons"]) if gate["reasons"] else ""
        print(f"  gate: {gate['verdict']}; whole {gate['whole']}, held-out {gate['heldout']}{why}")
    else:
        print("  gate: NOT RUN")
    if not (a.accept or a.reject):
        return 0
    if not a.by:
        print("  REFUSED: a decision needs a person's name (--by). The pipeline cannot approve its own change.")
        return 2
    if a.accept and (gate is None or gate["verdict"] != "passed"):
        print("  REFUSED: only a change that passed the gate can be accepted.")
        return 2
    sha = hashlib.sha256(cand.encode()).hexdigest()
    if sha != prop["sha256"]:
        print("  REFUSED: the candidate changed after the gate ran.")
        return 2
    decision = "accepted" if a.accept else "rejected"
    with APPROVALS.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"proposal": prop["id"], "record": prop["record"], "decision": decision, "by": a.by,
                            "why": a.why, "at": now(), "path": prop["path"], "sha256": sha}) + "\n")
    if a.accept:
        check_change(prop["path"], old, cand)
        real.write_text(cand, encoding="utf-8", newline="\n")
        print(f"  ACCEPTED by {a.by}: {prop['path']} updated. Commit it with improve/approvals.jsonl.")
    else:
        print(f"  REJECTED by {a.by}: nothing changed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
