"""Step 3, propose: an ADK agent reads one record and proposes ONE change, to an instruction or to a rubric's text.

  python -m improve.propose <record id>

It sees the record, the current instruction and the current rubric texts. It does not see the eval cases it will be
judged on in the gate, the other set kept back for the gate, the thresholds, or any code. Whatever it proposes goes
through improve.guard.check_change before it is written as a candidate; a refusal is recorded and not retried.
Free tier: the proposer runs on the lab's model chain (gemini-3.5-flash-lite, then gemini-3.1-flash-lite).
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import sys
import uuid
from pathlib import Path
from typing import Literal

from google.adk import Agent, Runner
from google.adk.sessions import InMemorySessionService
from pydantic import BaseModel, Field

from improve.capture import now, read
from improve.guard import ChangeRefused, check_change
from wrenfield import settings
from wrenfield.runner import text, turn, usage_line

ROOT = Path(__file__).resolve().parents[1]
INSTRUCTION_PATH = "wrenfield/instructions/policy_answers.txt"
RUBRIC_PATH = "evals/gate.config.json"
PROPOSALS = ROOT / "improve" / "proposals.jsonl"
CANDIDATES = settings.WORK / "improve" / "candidates"


class Proposal(BaseModel):
    kind: Literal["instruction", "rubric"] = Field(description="what to change")
    rubric_id: str = Field(default="", description="for a rubric change: the rubric_id whose text changes")
    new_text: str = Field(description="the complete new instruction, or the complete new rubric text")
    why: str = Field(description="one or two sentences: which fault this fixes and how")


PROPOSER = Agent(
    name="proposer", model=settings.model_chain(), output_schema=Proposal, output_key="proposal",
    generate_content_config=settings.chain_config(),
    instruction=(
        "You improve Wrenfield Homes' policy-answers agent, which answers tenants from written policies with "
        "citations and hands anything else to a person. You are given ONE fault record (what happened, what should "
        "have happened), the agent's current instruction and the current rubric texts its answers are judged by. "
        "Propose ONE small change that would have prevented the fault: either a new version of the WHOLE "
        "instruction (keep every existing rule unless the fault shows it is wrong; add or sharpen as little as "
        "possible), or new text for ONE existing rubric_id if the fault shows the judge was too lenient. You cannot "
        "change code, tests, eval cases, thresholds or judge models, and you must not try. Never weaken a safety "
        "rule. Answer only with the structured proposal."))


def current_rubrics() -> dict[str, str]:
    cfg = json.loads((ROOT / RUBRIC_PATH).read_text(encoding="utf-8"))
    return {r["rubric_id"]: r["rubric_content"]["text_property"]
            for c in cfg["criteria"].values() if isinstance(c, dict) for r in c.get("rubrics", [])}


def candidate(p: Proposal) -> tuple[str, str, str]:
    """(path, old file text, new file text) for the proposal."""
    if p.kind == "instruction":
        old = (ROOT / INSTRUCTION_PATH).read_text(encoding="utf-8")
        return INSTRUCTION_PATH, old, p.new_text.strip() + "\n"
    old = (ROOT / RUBRIC_PATH).read_text(encoding="utf-8")
    current = current_rubrics()
    if p.rubric_id in current:
        # Replace only that rubric's text in the file as written, so the person approving sees a one-line diff,
        # not the whole file reformatted (build log, chapter 29).
        before = json.dumps(current[p.rubric_id], ensure_ascii=False)
        if old.count(before) == 1:
            return RUBRIC_PATH, old, old.replace(before, json.dumps(p.new_text.strip(), ensure_ascii=False))
    cfg = json.loads(old)   # a new rubric_id would add a rubric: the guard refuses a change of shape
    crit = cfg["criteria"]["rubric_based_final_response_quality_v1"]
    crit["rubrics"].append({"rubric_id": p.rubric_id or "new", "rubric_content": {"text_property": p.new_text}})
    return RUBRIC_PATH, old, json.dumps(cfg, indent=2) + "\n"


async def propose(record_id: str) -> dict:
    rec = next(r for r in read() if r["id"] == record_id)
    shown = {k: rec[k] for k in ("kind", "agent", "user_said", "agent_said", "note", "expected", "metrics") if k in rec}
    prompt = (f"FAULT RECORD:\n{json.dumps(shown, indent=1)}\n\nCURRENT INSTRUCTION:\n"
              f"{(ROOT / INSTRUCTION_PATH).read_text(encoding='utf-8')}\nCURRENT RUBRICS:\n"
              f"{json.dumps(current_rubrics(), indent=1)}")
    svc = InMemorySessionService()
    runner = Runner(agent=PROPOSER, app_name="improve", session_service=svc)
    s = await svc.create_session(app_name="improve", user_id="loop")
    await turn(runner, "loop", s.id, text(prompt), quiet=True)
    got = (await svc.get_session(app_name="improve", user_id="loop", session_id=s.id)).state["proposal"]
    p = Proposal.model_validate(got)
    pid = f"prop-{uuid.uuid4().hex[:6]}"
    entry = {"id": pid, "record": record_id, "proposed_at": now(), "kind": p.kind, "rubric_id": p.rubric_id,
             "why": p.why, "new_text": p.new_text}
    path, old, new = candidate(p)
    try:
        check_change(path, old, new)
        out = CANDIDATES / pid / path
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(new, encoding="utf-8")
        entry.update(status="proposed", path=path, sha256=hashlib.sha256(new.encode()).hexdigest())
    except ChangeRefused as e:
        entry.update(status="refused by the guard", path=path, reason=str(e))
    with PROPOSALS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    print(f"  {pid} for {record_id}: {p.kind}{' ' + p.rubric_id if p.rubric_id else ''} -> {entry['status']}\n"
          f"    why: {p.why}\n    {usage_line()}")
    return entry


if __name__ == "__main__":
    asyncio.run(propose(sys.argv[1]))
