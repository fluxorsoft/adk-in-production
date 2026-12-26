"""Chapter 29, step 1 live: the capture plugin on two agents.

  python labs/ch29/live_capture.py

* the policy agent answers the five chapter 15 questions: each hand-over to a person becomes a record;
* the repairs line raises a job, a person REJECTS it: the rejection becomes a record.
The plugin changes nothing the agent does; it only writes records (out/improve/records.jsonl).
"""
import asyncio

from google.adk import Runner
from google.adk.apps import App
from google.adk.sessions import InMemorySessionService
from google.adk.tools.tool_confirmation import ToolConfirmation

from improve.capture import ImprovementCapture
from wrenfield.agents import policy_answers, repairs_line
from wrenfield.policies import QUESTIONS
from wrenfield.runner import answer, text, turn, usage_line


async def main() -> None:
    svc = InMemorySessionService()
    app = App(name="policy_agent", root_agent=policy_answers.build(),
              plugins=[ImprovementCapture("policy_answers")])
    r = Runner(app=app, session_service=svc)
    for q, expected in QUESTIONS:
        s = await svc.create_session(app_name="policy_agent", user_id="tenant")
        print(f"  Q: {q} (must {expected})")
        texts, _ = await turn(r, "tenant", s.id, text(q), quiet=True)
        print(f"    A: {' '.join(texts).strip()[:200]}")
        await asyncio.sleep(4)   # free tier: pace by model calls

    app = App(name="repairs_line", root_agent=repairs_line.build(), plugins=[ImprovementCapture("repairs_line")])
    r = Runner(app=app, session_service=svc)
    s = await svc.create_session(app_name="repairs_line", user_id="tenant")
    print("  repairs line: black mould at 14 Example Road; the person REJECTS the job")
    _, pending = await turn(r, "tenant", s.id, text(
        "14 Example Road, AB1 2CD. Black mould is spreading on the bedroom wall."), quiet=True)
    for fc in pending:
        texts, _ = await turn(r, "tenant", s.id, answer(fc.id, fc.name, ToolConfirmation(confirmed=False).model_dump()),
                              quiet=True)
        print(f"    A: {' '.join(texts).strip()[:200]}")
    print(f"  {usage_line()}")


asyncio.run(main())
