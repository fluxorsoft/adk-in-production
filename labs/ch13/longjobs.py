"""Chapter 13: dynamic workflows and long jobs in ADK 2.17.1.

  1. fan-out: ctx.run_node starts one child per contractor at run time, in parallel
  2. retry_config: a step that fails twice and works on the third attempt
  3. timeout: a step slower than its limit fails with NodeTimeoutError (and is retried if configured)
  4. rerun_on_resume: a step that asks a person, then runs again with the answer in ctx.resume_inputs
  5. cancel: abort_signal stops an invocation part-way; what is left in the session
  6. resume: the cancelled invocation run again by its invocation_id, in an App marked resumable
  7. resume after a FAILED step: the same call carries on from the failed step, earlier steps are not rerun
"""
import asyncio
import logging
import time

from google.adk import Context, Event, Runner, Workflow
from google.adk.apps import App
from google.adk.apps.app import ResumabilityConfig
from google.adk.events import RequestInput
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import RetryConfig, node

from wrenfield.runner import answer, text, turn


class OneLine(logging.Filter):
    """ADK logs every failed attempt with a full traceback; the lab keeps the one-line message."""
    def filter(self, record):
        record.exc_info, record.exc_text = None, None
        return True


logging.basicConfig(level=logging.WARNING, format="    adk log: %(message)s")
for h in logging.root.handlers:
    h.addFilter(OneLine())

CONTRACTORS = {"gas": "Northgate Gas (invented)", "electrics": "Brightwire Ltd (invented)",
               "roof": "Slate and Son (invented)"}


@node
async def notify(node_input: dict):
    await asyncio.sleep(1.0)                       # a slow outside call, one second each
    return {"trade": node_input["trade"], "notified": CONTRACTORS[node_input["trade"]]}


@node(rerun_on_resume=True)
async def dispatch(ctx: Context, node_input: str):
    t0 = time.time()
    trades = [t for t in CONTRACTORS if t in node_input]          # decided at run time, not in the graph
    results = await asyncio.gather(*[ctx.run_node(notify, node_input={"trade": t}, use_sub_branch=True)
                                     for t in trades])
    yield Event(state={"notified": results}, message=f"{len(results)} contractors notified in parallel in "
                f"{time.time() - t0:.1f} s (one at a time would take {len(results)} s)")


ATTEMPTS = []


@node(retry_config=RetryConfig(max_attempts=3, initial_delay=0.2, jitter=0.0))
def flaky_supplier(ctx: Context):
    ATTEMPTS.append(time.time())
    print(f"    flaky_supplier attempt {ctx.attempt_count}")
    if ctx.attempt_count < 3:
        raise ConnectionError("supplier API timed out")
    yield Event(message=f"supplier booked on attempt {ctx.attempt_count}")


@node(timeout=1.0, retry_config=RetryConfig(max_attempts=2, initial_delay=0.1, jitter=0.0))
async def slow_survey_system(ctx: Context):
    print(f"    slow_survey_system attempt {ctx.attempt_count} (limit 1.0 s, takes 3 s)")
    await asyncio.sleep(3)
    yield Event(message="never reached")


@node(rerun_on_resume=True)
async def ask_tenant_for_access(ctx: Context):
    if not ctx.resume_inputs:
        yield RequestInput(interrupt_id="access-1", message="Which morning can the contractor get in?")
        return
    yield Event(state={"access": ctx.resume_inputs["access-1"]},
                message=f"access agreed: {ctx.resume_inputs['access-1']}")


@node
async def long_report(ctx: Context):
    start = (ctx.state.get("pages_done") or 0) + 1        # carry on from the last page the session recorded
    for i in range(start, 11):
        yield Event(state={"pages_done": i})
        await asyncio.sleep(0.5)
    yield Event(message="report finished")


OUTSIDE_DOWN = [True]
RUNS = []


@node
async def record_job(ctx: Context):
    RUNS.append("record_job")
    yield Event(state={"recorded": True})


@node
async def send_letter(ctx: Context):
    RUNS.append("send_letter")
    if OUTSIDE_DOWN[0]:
        raise ConnectionError("the letter service is down")
    yield Event(state={"letter": "sent"}, message="letter sent")


async def run(wf, msg, **kw):
    svc = InMemorySessionService()
    r = Runner(node=wf, app_name=wf.name, session_service=svc)
    s = await svc.create_session(app_name=wf.name, user_id="u")
    try:
        _, pending = await turn(r, "u", s.id, text(msg), **kw)
    except Exception as e:   # noqa: BLE001  (the lab shows how a failure reaches the caller)
        print(f"    turn FAILED: {type(e).__name__}: {str(e)[:160]}")
        pending = []
    return r, svc, s, pending


async def main():
    print("== 1. fan-out with ctx.run_node")
    await run(Workflow(name="dispatch", edges=[("START", dispatch)]), "gas and electrics and roof")

    print("\n== 2. retry_config: fails twice, works on the third attempt")
    await run(Workflow(name="supplier", edges=[("START", flaky_supplier)]), "book the supplier")
    print(f"    gaps between attempts: {[round(b - a, 2) for a, b in zip(ATTEMPTS, ATTEMPTS[1:])]} s")

    print("\n== 3. timeout: a step slower than its limit, retried once, then the workflow fails")
    t0 = time.time()
    await run(Workflow(name="survey", edges=[("START", slow_survey_system)]), "fetch the survey")
    print(f"    gave up after {time.time() - t0:.1f} s")

    print("\n== 4. rerun_on_resume: ask a person, then run again with the answer")
    r, svc, s, pending = await run(Workflow(name="access", edges=[("START", ask_tenant_for_access)]), "arrange access")
    for fc in pending:
        await turn(r, "u", s.id, answer(fc.id, fc.name, {"result": "Tuesday 8am"}))

    print("\n== 5. cancel with abort_signal after 1.2 s")
    stop = asyncio.Event()
    asyncio.get_running_loop().call_later(1.2, stop.set)
    r, svc, s, _ = await run(Workflow(name="report", edges=[("START", long_report)]), "write the report",
                             abort_signal=stop)
    s = await svc.get_session(app_name="report", user_id="u", session_id=s.id)
    print(f"    after cancel: pages_done={s.state.get('pages_done')}, events kept={len(s.events)}")

    print("\n== 6. resume the cancelled invocation by its id (App with ResumabilityConfig(is_resumable=True))")
    app = App(name="report", root_agent=Workflow(name="report", edges=[("START", long_report)]),
              resumability_config=ResumabilityConfig(is_resumable=True))
    svc = InMemorySessionService()
    r = Runner(app=app, session_service=svc)
    s = await svc.create_session(app_name="report", user_id="u")
    stop = asyncio.Event()
    asyncio.get_running_loop().call_later(1.2, stop.set)
    await turn(r, "u", s.id, text("write the report"), quiet=True, abort_signal=stop)
    s = await svc.get_session(app_name="report", user_id="u", session_id=s.id)
    inv = s.events[-1].invocation_id
    print(f"    cancelled at pages_done={s.state.get('pages_done')}; resuming invocation {inv[:10]}...")
    try:
        await turn(r, "u", s.id, None, quiet=True, invocation_id=inv)
    except Exception as e:   # noqa: BLE001
        print(f"    resume FAILED: {type(e).__name__}: {str(e)[:200]}")
    s = await svc.get_session(app_name="report", user_id="u", session_id=s.id)
    msgs = [p.text for e in s.events for p in (e.content.parts if e.content and e.content.parts else []) if p.text]
    print(f"    after resume: pages_done={s.state.get('pages_done')}, last message: {msgs[-1] if msgs else None!r}")


asyncio.run(main())


async def resume_after_failure():
    print("\n== 7. resume after a FAILED step (the letter service is down, then back)")
    app = App(name="letters", root_agent=Workflow(name="letters", edges=[("START", record_job, send_letter)]),
              resumability_config=ResumabilityConfig(is_resumable=True))
    svc = InMemorySessionService()
    r = Runner(app=app, session_service=svc)
    s = await svc.create_session(app_name="letters", user_id="u")
    try:
        await turn(r, "u", s.id, text("record and write"), quiet=True)
    except Exception as e:   # noqa: BLE001
        print(f"    first run FAILED: {type(e).__name__}: {e}")
    s = await svc.get_session(app_name="letters", user_id="u", session_id=s.id)
    OUTSIDE_DOWN[0] = False
    await turn(r, "u", s.id, None, quiet=True, invocation_id=s.events[-1].invocation_id)
    s = await svc.get_session(app_name="letters", user_id="u", session_id=s.id)
    print(f"    after resume: state={dict(s.state)}; steps run in order: {RUNS}")


asyncio.run(resume_after_failure())
