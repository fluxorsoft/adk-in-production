"""Chapter 7: sessions and state in PostgreSQL.

  python labs/ch07/state.py scopes            the four kinds of state key, with no model at all
  python labs/ch07/state.py start             the repairs line pauses for a person's yes, then this process ENDS
  python labs/ch07/state.py answer <id> yes   a NEW process finds the pause in PostgreSQL and answers it
"""
import asyncio
import sys

from google.adk import Runner
from google.adk.events import Event, EventActions
from google.adk.sessions import DatabaseSessionService
from google.adk.tools.tool_confirmation import ToolConfirmation

from wrenfield import settings
from wrenfield.agents import repairs_line
from wrenfield.runner import answer, pending_pauses, text, turn, usage_line

APP = "repairs_line"


async def scopes(svc):
    a = await svc.create_session(app_name=APP, user_id="tenant-1")
    await svc.append_event(a, Event(author="lab", actions=EventActions(state_delta={
        "last_report": "boiler stopped",            # this session only
        "user:contact_by": "phone",                  # every session of tenant-1
        "app:line_open": "24 hours",                 # every session of every user of this app
        "temp:lookup_ms": 41,                        # this invocation only, never stored
    })))
    b = await svc.create_session(app_name=APP, user_id="tenant-1")
    c = await svc.create_session(app_name=APP, user_id="tenant-2")
    for label, s in (("same session", a), ("tenant-1, new session", b), ("tenant-2, new session", c)):
        s = await svc.get_session(app_name=APP, user_id=s.user_id, session_id=s.id)
        print(f"  {label:24s}: {dict(sorted(s.state.items()))}")


async def main():
    svc = DatabaseSessionService(settings.DB_URL)
    runner = Runner(agent=repairs_line.build(), app_name=APP, session_service=svc)
    cmd = sys.argv[1]
    if cmd == "scopes":
        await scopes(svc)
    elif cmd == "start":
        s = await svc.create_session(app_name=APP, user_id="tenant-1")
        print(f"  session {s.id}")
        _, pending = await turn(runner, "tenant-1", s.id, text(
            "14 Example Road, AB1 2CD. The bathroom extractor fan has stopped working."))
        print(f"  waiting for a person: {[p.name for p in pending]}; this process now exits")
    elif cmd == "answer":
        sid, decision = sys.argv[2], sys.argv[3] == "yes"
        s = await svc.get_session(app_name=APP, user_id="tenant-1", session_id=sid)
        found = pending_pauses(s.events)
        print(f"  new process: session has {len(s.events)} events; pauses waiting: {len(found)}")
        for fc, _ in found:
            await turn(runner, "tenant-1", sid,
                       answer(fc.id, fc.name, ToolConfirmation(confirmed=decision).model_dump()))
        s = await svc.get_session(app_name=APP, user_id="tenant-1", session_id=sid)
        print(f"  pauses waiting now: {len(pending_pauses(s.events))}")
    print("  " + usage_line())


asyncio.run(main())
