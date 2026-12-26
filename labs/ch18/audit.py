"""Chapter 18: an audit record per decision, built from the sessions in PostgreSQL: who, what, when, which agent.

  1. the triage jobs from chapter 12 (graph decisions, a surveyor, the sweeper)
  2. the repairs line confirmation from chapter 7: the person's answer carries no name
  3. the fix: the confirmation's payload says who answered; then every record has a who
"""
import asyncio
import json

from google.adk import Runner
from google.adk.sessions import DatabaseSessionService
from google.adk.tools.tool_confirmation import ToolConfirmation

from wrenfield import settings
from wrenfield.agents import repairs_line
from wrenfield.audit import records
from wrenfield.runner import answer, text, turn, usage_line


def show(rows):
    for r in rows:
        print(f"    {r['when'][11:19]}  {r['who']:28s} {r['what'][:70]}")


async def app_records(svc, app, user):
    out = []
    for meta in (await svc.list_sessions(app_name=app, user_id=user)).sessions:
        out += records(await svc.get_session(app_name=app, user_id=user, session_id=meta.id))
    return sorted(out, key=lambda r: r["when"])


async def main():
    svc = DatabaseSessionService(settings.DB_URL)
    print("== 1. triage (chapter 12)")
    tri = await app_records(svc, "triage", "call-handler-1")
    show(tri)
    print("\n== 2. repairs line (chapter 7)")
    rl = await app_records(svc, "repairs_line", "tenant-1")
    show(rl)
    print("\n== 3. a confirmation that says who answered")
    runner = Runner(agent=repairs_line.build(), app_name="repairs_line", session_service=svc)
    s = await svc.create_session(app_name="repairs_line", user_id="tenant-3")
    _, pending = await turn(runner, "tenant-3", s.id, text(
        "16 Example Road, AB1 2CD. The front door will not lock."), quiet=True)
    for fc in pending:
        await turn(runner, "tenant-3", s.id, answer(fc.id, fc.name, ToolConfirmation(
            confirmed=True, payload={"by": "call-handler-3"}).model_dump()), quiet=True)
    new = await app_records(svc, "repairs_line", "tenant-3")
    show(new)
    everything = tri + rl + new
    unknown = [r for r in everything if r["who"] == "person:unknown"]
    print(f"\n  {len(everything)} records; person not named in {len(unknown)}")
    path = settings.WORK / "audit.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in everything) + "\n")
    print(f"  written to out/{path.name}; one record: {json.dumps(new[-1])[:300]}")
    print("  " + usage_line())


asyncio.run(main())
