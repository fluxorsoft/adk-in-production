"""Chapter 24: the human in the loop through the deployed agent's API (Agent Runtime, managed Sessions).
Every command is a NEW process, as a surveyor's screen or a scheduler would be.

  python labs/ch24/signoff.py start "<report>"            create a managed session, run to the surveyor's pause
  python labs/ch24/signoff.py inbox naive|fixed            the surveyor's inbox from get_session (camelCase JSON)
  python labs/ch24/signoff.py answer <id> <decision> <by>  approve | reject
  python labs/ch24/signoff.py sweep <seconds>              answer "timeout" to pauses older than that
  python labs/ch24/signoff.py show <id>                    the job's state on the managed session
  python labs/ch24/signoff.py laptop-session               a session made from the laptop through VertexAiSessionService

Two JSON shapes from one agent: stream_query events use snake_case keys (function_call); get_session returns camelCase
(functionCall) and lists every Part field, null when unset. A reader that knows one spelling finds no pause at all.
"""
import asyncio
import json
import sys
import time

from wrenfield import gcp, settings
from wrenfield.runner import pending_pauses

USER = "call-handler-1"
KEEP = ("category", "job", "status", "surveyor_answer", "answered_by", "make_safe_by", "investigate_by")
NAME = (settings.WORK / "cloud" / "runtime.txt").read_text().strip()
agent = gcp.client().agent_engines.get(name=NAME)


def stream(session_id: str, message: dict) -> None:
    t = time.time()
    for ev in agent.stream_query(user_id=USER, session_id=session_id, message=message):
        for p in (ev.get("content") or {}).get("parts") or []:
            if p.get("text"):
                print(f"    [{ev.get('author')}] {p['text'].strip()[:200]}")
            if p.get("function_call"):
                print(f"    [{ev.get('author')}] PAUSE {p['function_call']['name']}")
    print(f"    ({time.time() - t:.1f} s)")


def sessions() -> list[dict]:
    r = agent.list_sessions(user_id=USER)
    return r.get("sessions", []) if isinstance(r, dict) else list(r)


def naive_pauses(events: list[dict]) -> list[str]:
    """Written against stream_query's snake_case events: on get_session's camelCase JSON it finds nothing."""
    asked, done = {}, set()
    for ev in events:
        for p in (ev.get("content") or {}).get("parts") or []:
            if p.get("function_call") and p["function_call"]["name"] == "adk_request_input":
                asked[p["function_call"]["id"]] = 1
            if p.get("function_response"):
                done.add(p["function_response"]["id"])
    return [k for k in asked if k not in done]


def answer(sid: str, fc: dict, decision: str, by: str) -> None:
    print(f"  {by} answers {decision!r}")
    stream(sid, {"role": "user", "parts": [{"function_response": {
        "id": fc["id"], "name": fc["name"], "response": {"result": decision, "by": by}}}]})


cmd = sys.argv[1]
if cmd == "start":
    t = time.time()
    s = agent.create_session(user_id=USER)
    print(f"  session {s['id']} (create on the deployed agent: {time.time() - t:.1f} s)")
    stream(s["id"], {"role": "user", "parts": [{"text": sys.argv[2]}]})
elif cmd == "inbox":
    naive, total = sys.argv[2] == "naive", 0
    for meta in sessions():
        s = agent.get_session(user_id=USER, session_id=meta["id"])
        total += len(naive_pauses(s["events"]) if naive else pending_pauses(s["events"], names=("adk_request_input",)))
    print(f"  {'naive (snake_case only)' if naive else 'fixed (both spellings)'} inbox: {total} job(s) waiting "
          f"for a surveyor")
elif cmd == "answer":
    sid, decision, by = sys.argv[2:5]
    s = agent.get_session(user_id=USER, session_id=sid)
    found = pending_pauses(s["events"], names=("adk_request_input",))
    print(f"  new process: {len(found)} pause(s) waiting in session {sid[:8]}...")
    for fc, _ in found:
        answer(sid, fc, decision, by)
elif cmd == "sweep":
    limit, done = float(sys.argv[2]), 0
    for meta in sessions():
        s = agent.get_session(user_id=USER, session_id=meta["id"])
        for fc, ts in pending_pauses(s["events"], names=("adk_request_input",)):
            age = time.time() - float(ts)
            print(f"    session {meta['id'][:8]} pause waiting {age:.0f} s (limit {limit:.0f} s)")
            if age > limit:
                answer(meta["id"], fc, "timeout", "sweeper")
                done += 1
    print(f"  timed out: {done}")
elif cmd == "show":
    s = agent.get_session(user_id=USER, session_id=sys.argv[2])
    st = s.get("state", {})
    print("  " + json.dumps({k: st[k] for k in KEEP if k in st}),
          f"| waiting: {len(pending_pauses(s['events'], names=('adk_request_input',)))}")
elif cmd == "laptop-session":
    from google.adk.sessions import VertexAiSessionService

    async def one():
        svc = VertexAiSessionService(project=gcp.PROJECT, location=gcp.AGENT_REGION,
                                     agent_engine_id=NAME.split("/")[-1])
        t = time.time()
        s = await svc.create_session(app_name="triage", user_id="laptop-check")
        print(f"  VertexAiSessionService.create_session from the laptop: {time.time() - t:.1f} s")
        await svc.delete_session(app_name="triage", user_id="laptop-check", session_id=s.id)
    asyncio.run(one())
