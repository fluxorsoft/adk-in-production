"""Chapter 8: the six callback points, seen by a plugin, then a preview of the guard plugin (chapter 19)."""
import asyncio

from google.adk import Agent, Runner
from google.adk.apps import App
from google.adk.sessions import InMemorySessionService

from wrenfield import settings
from wrenfield.guard import RepairsLineGuard
from wrenfield.plugins import CallbackTracer
from wrenfield.runner import text, turn, usage_line
from wrenfield.tools import look_up_tenancy, raise_repair

agent = Agent(name="repairs_line", model=settings.model_chain(), tools=[look_up_tenancy, raise_repair],
              instruction="You take repair reports for Wrenfield Homes. Look up the tenancy, then raise one routine "
                          "repair and give the job reference. Be brief.")


async def run(app, msg):
    svc = InMemorySessionService()
    r = Runner(app=app, session_service=svc)
    s = await svc.create_session(app_name=app.name, user_id="tenant-1")
    await turn(r, "tenant-1", s.id, text(msg), quiet=True)
    s = await svc.get_session(app_name=app.name, user_id="tenant-1", session_id=s.id)
    return next(p.text for e in s.events if e.author == "user" for p in e.content.parts if p.text)


async def main():
    tracer = CallbackTracer()
    print("== 1. every callback point, in order")
    await run(App(name="ch08", root_agent=agent, plugins=[tracer]),
              "14 Example Road, AB1 2CD. The hallway light switch is loose.")
    print(f"   points seen: {', '.join(dict.fromkeys(tracer.seen))}")

    print("\n== 2. guard plugin preview: the card number never reaches the model or the session")
    guard = RepairsLineGuard()
    stored = await run(App(name="ch08", root_agent=agent, plugins=[guard]),
              "14 Example Road, AB1 2CD, my door lock is broken. Charge the call-out to 4111 1111 1111 1111.")
    print(f"   the model saw:       {guard.seen_by_model[0][:120]!r}")
    print(f"   the session stored:  {stored[:120]!r}")
    print("   " + usage_line())


asyncio.run(main())
