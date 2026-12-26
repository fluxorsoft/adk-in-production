"""Chapter 12: the human in the loop. Every command is a NEW process; sessions live in PostgreSQL.

  python labs/ch12/signoff.py start "<report>"          run to the surveyor's pause, print the session id, exit
  python labs/ch12/signoff.py answer <id> <decision> <by> a person answers: approve | reject
  python labs/ch12/signoff.py sweep <seconds>            the time-out: answer "timeout" to pauses older than that
  python labs/ch12/signoff.py show <id>                  the job's state
  python labs/ch12/signoff.py inbox naive|fixed          the surveyor's inbox read from the API's JSON (camelCase)
"""
import asyncio
import json
import sys

from google.adk import Runner
from google.adk.sessions import DatabaseSessionService

from wrenfield import settings
from wrenfield.agents import triage
from wrenfield.runner import answer, pending_pauses, text, turn, usage_line
from wrenfield.sweeper import sweep

USER = "call-handler-1"
KEEP = ("category", "job", "status", "surveyor_answer", "answered_by", "make_safe_by", "investigate_by")


def naive_inbox(events_json: list[dict]) -> list[str]:
    """A client written against the Python objects: it looks for snake_case keys only."""
    asked, done = {}, set()
    for ev in events_json:
        for p in (ev.get("content") or {}).get("parts") or []:
            if "function_call" in p and p["function_call"]["name"] == "adk_request_input":
                asked[p["function_call"]["id"]] = p["function_call"]
            if "function_response" in p:
                done.add(p["function_response"]["id"])
    return [k for k in asked if k not in done]


async def main():
    svc = DatabaseSessionService(settings.DB_URL)
    runner = Runner(node=triage.build(), app_name=triage.APP, session_service=svc)
    cmd = sys.argv[1]
    if cmd == "start":
        s = await svc.create_session(app_name=triage.APP, user_id=USER)
        print(f"  session {s.id}")
        await turn(runner, USER, s.id, text(sys.argv[2]), quiet=True)
    elif cmd == "answer":
        sid, decision, by = sys.argv[2], sys.argv[3], sys.argv[4]
        s = await svc.get_session(app_name=triage.APP, user_id=USER, session_id=sid)
        found = pending_pauses(s.events, names=("adk_request_input",))
        print(f"  new process: {len(found)} pause(s) waiting in session {sid[:8]}...")
        for fc, _ in found:
            print(f"  {by} answers {decision!r}")
            await turn(runner, USER, sid, answer(fc.id, fc.name, {"result": decision, "by": by}))
    elif cmd == "sweep":
        done = await sweep(runner, svc, triage.APP, USER, float(sys.argv[2]))
        print(f"  timed out: {len(done)}")
    elif cmd == "show":
        s = await svc.get_session(app_name=triage.APP, user_id=USER, session_id=sys.argv[2])
        print("  " + json.dumps({k: s.state[k] for k in KEEP if k in s.state}),
              f"| waiting: {len(pending_pauses(s.events, names=('adk_request_input',)))}")
    elif cmd == "inbox":
        resp = await svc.list_sessions(app_name=triage.APP, user_id=USER)
        total = 0
        for meta in resp.sessions:
            s = await svc.get_session(app_name=triage.APP, user_id=USER, session_id=meta.id)
            # The JSON an HTTP API returns (adk web / api_server and Agent Runtime use camelCase field names).
            events_json = [e.model_dump(mode="json", by_alias=True, exclude_none=True) for e in s.events]
            if sys.argv[2] == "naive":
                total += len(naive_inbox(events_json))
            else:
                total += len(pending_pauses(events_json, names=("adk_request_input",)))
        print(f"  {sys.argv[2]} client: {total} job(s) waiting for sign-off" +
              ("  <- the surveyor sees 'nothing to sign'" if total == 0 else ""))
    print("  " + usage_line())


asyncio.run(main())
