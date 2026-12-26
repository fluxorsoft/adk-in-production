"""Proposal ids for scripts: `python -m improve.ls all` or `python -m improve.ls ungated` (proposed, no gate yet)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _lines(name: str) -> list[dict]:
    p = ROOT / "improve" / name
    return [json.loads(x) for x in p.read_text(encoding="utf-8").splitlines() if x] if p.exists() else []


gated = {g["proposal"] for g in _lines("gates.jsonl")}
for p in _lines("proposals.jsonl"):
    if sys.argv[1] == "all" or (p["status"] == "proposed" and p["id"] not in gated):
        print(p["id"])
