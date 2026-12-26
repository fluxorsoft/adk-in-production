"""Chapter 20: a rubric change is a decision a person makes, so it is recorded like one.

Shows what changes between two eval configs (rubric by rubric), then appends an approval record to
evals/rubric-approvals.jsonl: who approved, when, the hash of the new config, and why. `run.sh` uses the new config
only when an approval for that exact file content exists. Held-out cases are not touched by a rubric change.

    python labs/ch20/approve_rubric.py evals/sim-v1.config.json evals/sim-v2.config.json --by NAME --why "..."
    python labs/ch20/approve_rubric.py --check evals/sim-v2.config.json
"""
import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

LOG = Path("evals/rubric-approvals.jsonl")


def rubrics(path):
    cfg = json.loads(Path(path).read_text())
    out = {}
    for metric, c in cfg["criteria"].items():
        for r in c.get("rubrics", []):
            out[f"{metric}/{r['rubric_id']}"] = r["rubric_content"]["text_property"]
    return out


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]


def approved(path):
    want = digest(path)
    if not LOG.exists():
        return None
    for line in LOG.read_text().splitlines():
        rec = json.loads(line)
        if rec["config"] == str(path).replace("\\", "/") and rec["sha256_16"] == want:
            return rec
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old", nargs="?")
    ap.add_argument("new")
    ap.add_argument("--by")
    ap.add_argument("--why", default="")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        rec = approved(a.new)
        print(f"  {a.new}: " + (f"approved by {rec['by']} at {rec['when']}" if rec else "NOT approved"))
        sys.exit(0 if rec else 1)
    old, new = rubrics(a.old), rubrics(a.new)
    print(f"  rubric change {a.old} -> {a.new}")
    for k in old.keys() - new.keys():
        print(f"    - removed {k}: {old[k][:110]}")
    for k in new.keys() - old.keys():
        print(f"    + added   {k}: {new[k][:110]}")
    for k in old.keys() & new.keys():
        if old[k] != new[k]:
            print(f"    ~ changed {k}")
    if not a.by:
        print("  not approved: pass --by NAME (a person, not the pipeline)")
        sys.exit(1)
    rec = {"when": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "by": a.by,
           "config": str(a.new).replace("\\", "/"), "sha256_16": digest(a.new), "replaces": str(a.old), "why": a.why}
    with LOG.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"  approval recorded in {LOG}: {rec['by']} at {rec['when']}")


main()
