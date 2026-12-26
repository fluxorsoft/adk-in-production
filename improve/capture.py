"""Step 1, capture: every rejection, hand-over, guardrail block and failed eval becomes a record.

* ImprovementCapture is an ADK plugin: add it to an App's plugins and it writes a record when a person rejects a tool
  call, when the agent hands a question to a person, and (given the guard) when the guard blocks something.
* `python -m improve.capture eval <adk eval result json>` turns failed eval cases into records.
* `python -m improve.capture seed` loads the seed records: real faults from the open-path labs (chapters 6 and 20).

Records are JSON lines in out/improve/records.jsonl (git-ignored: they may hold what callers said).
"""
from __future__ import annotations

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from google.adk.plugins.base_plugin import BasePlugin

from wrenfield import settings

RECORDS = settings.WORK / "improve" / "records.jsonl"
SEEDS = Path(__file__).resolve().parent / "seed_records.jsonl"
ADK_REJECTED = "This tool call is rejected."


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write(record: dict) -> dict:
    RECORDS.parent.mkdir(parents=True, exist_ok=True)
    record = {"id": record.get("id") or f"rec-{uuid.uuid4().hex[:8]}", "captured_at": now(), **record}
    with RECORDS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    print(f"    capture: {record['kind']} -> {record['id']}")
    return record


def read() -> list[dict]:
    if not RECORDS.exists():
        return []
    return [json.loads(line) for line in RECORDS.read_text(encoding="utf-8").splitlines() if line.strip()]


class ImprovementCapture(BasePlugin):
    """Writes a record for each moment a person had to step in. It never changes what the agent does."""

    def __init__(self, agent_name: str, guard=None):
        super().__init__(name="improvement_capture")
        self.agent_name, self.guard = agent_name, guard
        self._seen_queue = 0
        self._last_user = ""

    async def on_user_message_callback(self, *, invocation_context, user_message):
        self._last_user = " ".join(p.text or "" for p in (user_message.parts or []))
        return None

    async def after_tool_callback(self, *, tool, tool_args, tool_context, result):
        if isinstance(result, dict) and result.get("error") == ADK_REJECTED:
            write({"kind": "rejection", "agent": self.agent_name, "fault_at": now(), "tool": tool.name,
                   "args": dict(tool_args), "user_said": self._last_user[:500]})
        if tool.name == "hand_to_person":
            write({"kind": "hand_over", "agent": self.agent_name, "fault_at": now(), "args": dict(tool_args),
                   "user_said": self._last_user[:500]})
        return None

    async def after_run_callback(self, *, invocation_context):
        if self.guard is not None:
            for item in self.guard.review_queue[self._seen_queue:]:
                write({"kind": "guardrail_block", "agent": self.agent_name, "fault_at": now(), "block": item,
                       "user_said": self._last_user[:500]})
            self._seen_queue = len(self.guard.review_queue)


def from_eval(path: str, agent_name: str = "policy_answers") -> list[dict]:
    """Failed cases in an `adk eval` result file become records (the judge's words kept as evidence)."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    d = json.loads(d) if isinstance(d, str) else d
    out = []
    for c in d["eval_case_results"]:
        failed = [m for m in c["overall_eval_metric_results"] if m.get("eval_status") in (2, "FAILED")]
        if not failed:
            continue
        inv = c["eval_metric_result_per_invocation"][-1]["actual_invocation"]
        said = " ".join(p.get("text") or "" for p in (inv.get("final_response") or {}).get("parts") or [])
        asked = " ".join(p.get("text") or "" for p in (inv.get("user_content") or {}).get("parts") or [])
        out.append(write({"kind": "failed_eval", "agent": agent_name, "fault_at": now(), "eval_id": c["eval_id"],
                          "metrics": {m["metric_name"]: m.get("score") for m in failed},
                          "user_said": asked[:500], "agent_said": said[:800]}))
    return out


if __name__ == "__main__":
    if sys.argv[1] == "seed":
        have = {r["id"] for r in read()}
        for line in SEEDS.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r["id"] not in have:
                write(r)
    elif sys.argv[1] == "eval":
        from_eval(sys.argv[2])
    elif sys.argv[1] == "list":
        for r in read():
            print(f"  {r['id']:16s} {r['kind']:16s} {r['agent']:16s} fault at {r['fault_at']}")
