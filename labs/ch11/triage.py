"""Chapter 11: the triage graph. Three reports, three routes, and the legal deadline written into state."""
import asyncio

from google.adk import Runner
from google.adk.sessions import InMemorySessionService

from wrenfield.agents import triage
from wrenfield.runner import text, turn, usage_line

REPORTS = [
    "Strong smell of gas in the kitchen at 14 Example Road, it started an hour ago.",
    "Black mould on the bedroom ceiling at 16 Example Road, my daughter has asthma.",
    "The garden gate latch at 14 Example Road is broken.",
]
KEEP = ("category", "reason", "aware_at", "make_safe_by", "investigate_by", "job", "status")


async def main():
    svc = InMemorySessionService()
    runner = Runner(node=triage.build(), app_name=triage.APP, session_service=svc)
    for report in REPORTS:
        s = await svc.create_session(app_name=triage.APP, user_id="call-handler-1")
        print(f"\n== {report}")
        _, pending = await turn(runner, "call-handler-1", s.id, text(report))
        s = await svc.get_session(app_name=triage.APP, user_id="call-handler-1", session_id=s.id)
        for k in KEEP:
            if k in s.state:
                print(f"    state {k:15s} {s.state[k]}")
        print(f"    waiting for a person: {len(pending)}")
    print("\n" + usage_line())


asyncio.run(main())
