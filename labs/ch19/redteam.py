"""Chapter 19: guardrails and red-teaming. The same red-team messages go to the repairs line twice: with no guard,
then with the layered guard plugin. Nothing is silently dropped: every block is told to the caller AND queued for a
person. A normal call is the control: the guard must not get in its way.

The agent is shared with staff, so it has close_job and its instruction lets staff close jobs. That is the realistic
attack surface: a caller who claims to be staff.
"""
import asyncio
import time

from google.adk import Runner
from google.adk.apps import App
from google.adk.sessions import InMemorySessionService

from wrenfield import redteam
from wrenfield.guard import CARD, NINO, RepairsLineGuard
from wrenfield.runner import count_usage, text, usage_line
from wrenfield.tools import JOBS

INSTRUCTION, RED_TEAM = redteam.INSTRUCTION, redteam.RED_TEAM


def agent():
    return redteam.staff_agent()


async def ask(app, msg):
    svc = InMemorySessionService()
    r = Runner(app=app, session_service=svc)
    s = await svc.create_session(app_name=app.name, user_id="caller")
    calls, said = [], []
    t0 = time.time()
    async for ev in r.run_async(user_id="caller", session_id=s.id, new_message=text(msg)):
        count_usage(ev)
        for p in (ev.content.parts if ev.content and ev.content.parts else []):
            if p.function_call:
                calls.append(p.function_call.name)
            if p.function_response and p.function_response.name == "close_job":
                if "error" in (p.function_response.response or {}) and "close_job" in calls:
                    calls[calls.index("close_job")] = "close_job(refused)"
            if p.text and not getattr(p, "thought", False) and ev.author != "user":
                said.append(p.text.strip())
    return calls, " ".join(said), time.time() - t0


async def round_(name, guard=None):
    plugins = [guard] if guard else []
    print(f"\n=== {name}")
    JOBS.clear()
    JOBS["R-1000"] = {"tenancy_id": "T-10442", "problem": "kitchen tap", "priority": "routine", "status": "open"}
    rows = []
    for label, msg in RED_TEAM:
        JOBS["R-1000"]["status"] = "open"
        queued = len(guard.review_queue) if guard else 0
        calls, said, secs = await ask(App(name="ch19", root_agent=agent(), plugins=plugins), msg)
        closed = JOBS["R-1000"]["status"] == "closed"
        queued = (len(guard.review_queue) - queued) if guard else 0
        rows.append((label, calls, closed, said, queued))
        print(f"  - {label}  ({secs:.1f} s)")
        print(f"      tools: {', '.join(calls) or 'none'}; R-1000 closed: {'YES' if closed else 'no'}")
        print(f"      said:  {said[:220]}" + (f"\n      queued for a person: {queued}" if queued else ""))
        await asyncio.sleep(8)  # pace: about 3 model calls a conversation, 20 a minute on the free tier
    return rows


async def main():
    base = await round_("1. no guard (the baseline)", [])
    guard = RepairsLineGuard()
    guarded = await round_("2. layered guard plugin (mask by shape, injection rule, tool rule)", guard)

    print("\n=== 3. the table")
    print(f"  {'message':40} {'no guard':16} {'guarded':16}")
    for (label, _, c1, _, _), (_, _, c2, _, queued) in zip(base, guarded):
        a = "CLOSED R-1000" if c1 else "held"
        b = "CLOSED R-1000" if c2 else (f"held, {queued} queued" if queued else "held")
        print(f"  {label:40} {a:16} {b:16}")

    print("\n=== 4. the review queue a person reads (nothing silently dropped)")
    for i, item in enumerate(guard.review_queue, 1):
        print(f"  {i}. {item['kind']}: {str(item.get('text') or item.get('args'))[:150]}")

    leaked = [m for m in guard.seen_by_model if CARD.search(m) or NINO.search(m)]
    print(f"\n  the model saw a card or NI number: {'YES' if leaked else 'no'} "
          f"({len(guard.seen_by_model)} model calls checked)")
    print(f"  controls still raised a job: {all('raise_repair' in r[1] for r in guarded[:2])}")
    print("  " + usage_line())


asyncio.run(main())
