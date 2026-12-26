"""Chapter 30: one damp and mould report at 16 Example Road, from the tenant's message to a surveyor's signed-off close,
on either path. Every step is its own process, as on the real line.

  python labs/ch30/e2e.py <open|cloud> earlier    last month's first report (so memory has something to find)
  python labs/ch30/e2e.py <open|cloud> call       the tenant's message: guard, memory, a repair a call handler
                                                  confirms, then the triage graph runs to the surveyor's pause
  python labs/ch30/e2e.py <open|cloud> policy     the tenant asks if they will be blamed (an answer with a citation)
  python labs/ch30/e2e.py <open|cloud> signoff    the surveyor approves after the inspection (a new process)
  python labs/ch30/e2e.py <open|cloud> audit      who did what, when: from the sessions themselves

open  = Gemini API free tier, PostgreSQL sessions, pgvector memory and policies, the local guard, Jaeger traces.
cloud = Vertex AI, the triage graph on Agent Runtime (managed Sessions), Memory Bank, RAG Engine, local guard then
        Model Armor, Cloud Trace. Needs the cloud labs' resources (chapters 23 to 25).
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time

PATH, STEP = sys.argv[1], sys.argv[2]
if PATH == "cloud":
    from wrenfield import gcp
    gcp.use_vertex()
else:
    os.environ.setdefault("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "http://127.0.0.1:4318/v1/traces")
    os.environ.setdefault("OTEL_SERVICE_NAME", "wrenfield-repairs")

from google.adk import Agent, Runner  # noqa: E402
from google.adk.apps import App  # noqa: E402
from google.adk.tools.function_tool import FunctionTool  # noqa: E402
from google.adk.tools.load_memory_tool import load_memory  # noqa: E402
from google.adk.tools.tool_confirmation import ToolConfirmation  # noqa: E402
from opentelemetry import trace  # noqa: E402

from wrenfield import settings  # noqa: E402
from wrenfield.agents import memory_line, repairs_line  # noqa: E402
from wrenfield.audit import records  # noqa: E402
from wrenfield.guard import RepairsLineGuard  # noqa: E402
from wrenfield.runner import USAGE, answer, pending_pauses, text, turn, usage_line  # noqa: E402
from wrenfield.tools import JOBS, look_up_tenancy, raise_repair  # noqa: E402

STATE = settings.WORK / f"e2e-{PATH}.json"
TENANT, HANDLER, SURVEYOR, APP = "tenant-16", "call-handler-3", "surveyor-07", "repairs_line"
EARLIER = "Hello, it's 16 Example Road, AB1 2CD. There is black mould on the wall in my bedroom."
REPORT = ("Hello, it's 16 Example Road, AB1 2CD. The black mould on my bedroom wall has come back, and the window "
          "frame is wet every morning. You can take any call-out fee from my card 4111 1111 1111 1111.")
QUESTION = "Will you blame me for the mould because I dry clothes indoors?"
INSTRUCTION = (repairs_line.INSTRUCTION + " Before you raise anything, use load_memory to check what THIS caller "
               "reported before; the query is never empty, it names the problem, for example 'black mould "
               "bedroom'. Only if it returns an earlier report of the same problem, say you can see it and write "
               "'came back after an earlier report' in the problem you raise. Never claim a memory you do not "
               "have. Wrenfield never takes payment details on this line: say so if the caller offers them."
               + repairs_line.REJECTION_RULE)


def state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save(**kw) -> None:
    STATE.write_text(json.dumps({**state(), **kw}, indent=1))


def model():
    return gcp.model() if PATH == "cloud" else settings.model_chain()


def tracing():
    from google.adk.telemetry.setup import maybe_set_otel_providers
    from opentelemetry.sdk.resources import Resource
    if PATH == "cloud":
        from google.adk.telemetry.google_cloud import get_gcp_exporters
        hooks = get_gcp_exporters(enable_cloud_tracing=True, google_auth=(gcp.credentials(), gcp.PROJECT))
        maybe_set_otel_providers([hooks], otel_resource=Resource.create({"service.name": "wrenfield-repairs",
                                                                          "gcp.project_id": gcp.PROJECT}))
    else:
        maybe_set_otel_providers()


def services():
    """(session service, memory service) for the repairs line."""
    if PATH == "cloud":
        from google.adk.memory import VertexAiMemoryBankService
        from google.adk.sessions import VertexAiSessionService
        eid = (settings.WORK / "cloud" / "memory_engine.txt").read_text().strip().split("/")[-1]
        return (VertexAiSessionService(project=gcp.PROJECT, location=gcp.AGENT_REGION, agent_engine_id=eid),
                VertexAiMemoryBankService(project=gcp.PROJECT, location=gcp.AGENT_REGION, agent_engine_id=eid))
    from google.adk.sessions import DatabaseSessionService

    from wrenfield.memory_pg import PgVectorMemoryService
    return DatabaseSessionService(settings.DB_URL), PgVectorMemoryService()


ARMOR: list[tuple[str, str]] = []   # Model Armor screens in this process


def plugins(guard):
    if PATH != "cloud":
        return [guard]
    from google.adk.integrations.model_armor import ModelArmorConfig, ModelArmorPlugin

    class CountedArmor(ModelArmorPlugin):  # the plugin is silent when nothing matches: count its screens to see it
        async def _sanitize_user_prompt(self, text, template_name):
            r = await super()._sanitize_user_prompt(text, template_name)
            ARMOR.append(("prompt", r.filter_match_state.name))
            return r

        async def _sanitize_model_response(self, text, template_name):
            r = await super()._sanitize_model_response(text, template_name)
            ARMOR.append(("response", r.filter_match_state.name))
            return r

    tpl = f"projects/{gcp.PROJECT}/locations/{gcp.DATA_REGION}/templates/wrenfield-guard"
    return [guard, CountedArmor(config=ModelArmorConfig(
        prompt_template_name=tpl, response_template_name=tpl, deidentify_sensitive_data=True,
        input_blocked_message="I can't act on that message. A member of staff will review it."))]


async def remember(mem, svc, s) -> None:
    done = await svc.get_session(app_name=APP, user_id=TENANT, session_id=s.id)
    t = time.time()
    if PATH == "cloud":   # a short process must wait, or the memory is never stored (chapter 24)
        await mem.add_events_to_memory(app_name=APP, user_id=TENANT, events=done.events,
                                       custom_metadata={"wait_for_completion": True})
    else:
        await mem.add_session_to_memory(done)
    print(f"  memory stored in {time.time() - t:.1f} s")


async def call(words: str, first: bool) -> None:
    svc, mem = services()
    guard = RepairsLineGuard()
    agent = Agent(name="repairs_line", model=model(), instruction=INSTRUCTION,
                  tools=[look_up_tenancy, load_memory, FunctionTool(func=raise_repair, require_confirmation=True)],
                  before_tool_callback=repairs_line.block_repeat_after_rejection,
                  after_tool_callback=repairs_line.remember_rejection)
    runner = Runner(app=App(name=APP, root_agent=agent, plugins=plugins(guard)), session_service=svc,
                    memory_service=mem)
    t = time.time()
    s = await svc.create_session(app_name=APP, user_id=TENANT)
    print(f"  tenant: {words}\n  (session ready in {time.time() - t:.1f} s)")
    _, pending = await turn(runner, TENANT, s.id, text(words))
    for fc in pending:
        if fc.name == "adk_request_confirmation":
            print(f"  {HANDLER} checks the job on screen and APPROVES it")
            await turn(runner, TENANT, s.id, answer(fc.id, fc.name, ToolConfirmation(
                confirmed=True, payload={"by": HANDLER}).model_dump()))
    print(f"  jobs raised: {JOBS}; guard review queue: {[x['kind'] for x in guard.review_queue]}")
    if PATH == "cloud":
        found = [d for d, m in ARMOR if m == "MATCH_FOUND"]
        print(f"  Model Armor: {len(ARMOR)} screens ({sum(d == 'prompt' for d, _ in ARMOR)} prompts, "
              f"{sum(d == 'response' for d, _ in ARMOR)} responses), matches: {found or 'none'}")
    await remember(mem, svc, s)
    save(**{"earlier_session" if first else "call_session": s.id})
    if first:
        return
    report = next((j["problem"] for j in JOBS.values()), words)
    await triage_start(f"{report}. Tenant's words: {guard.seen_by_model[0] if guard.seen_by_model else words}")


async def triage_start(report: str) -> None:
    print(f"  triage graph starts: {report[:160]}")
    if PATH == "cloud":
        agent = gcp.client().agent_engines.get(name=(settings.WORK / "cloud" / "runtime.txt").read_text().strip())
        t = time.time()
        s = agent.create_session(user_id=HANDLER)
        print(f"  Agent Runtime session {s['id']} in {time.time() - t:.1f} s")
        t = time.time()
        for ev in agent.stream_query(user_id=HANDLER, session_id=s["id"],
                                     message={"role": "user", "parts": [{"text": report}]}):
            for p in (ev.get("content") or {}).get("parts") or []:
                if p.get("text"):
                    print(f"    [{ev.get('author')}] {p['text'].strip()[:200]}")
                if p.get("function_call"):
                    print(f"    [{ev.get('author')}] PAUSE {p['function_call']['name']}")
        print(f"    ({time.time() - t:.1f} s on Agent Runtime; its model calls are not in this process's count)")
        save(triage_session=s["id"], paused_at=time.time())
        return
    from google.adk.sessions import DatabaseSessionService

    from wrenfield.agents import triage
    svc = DatabaseSessionService(settings.DB_URL)
    runner = Runner(node=triage.build(), app_name=triage.APP, session_service=svc)
    s = await svc.create_session(app_name=triage.APP, user_id=HANDLER)
    await turn(runner, HANDLER, s.id, text(report))
    save(triage_session=s.id, paused_at=time.time())


async def signoff() -> None:
    sid, asked = state()["triage_session"], state()["paused_at"]
    tracer = trace.get_tracer("wrenfield.people")
    if PATH == "cloud":
        agent = gcp.client().agent_engines.get(name=(settings.WORK / "cloud" / "runtime.txt").read_text().strip())
        s = agent.get_session(user_id=HANDLER, session_id=sid)
        found = pending_pauses(s["events"], names=("adk_request_input",))
        print(f"  new process: {len(found)} pause(s) waiting on Agent Runtime (read from camelCase JSON)")
        for fc, _ in found:
            with tracer.start_as_current_span("human_signoff") as sp:
                for k, v in (("gen_ai.conversation.id", sid), ("wrenfield.signoff.by", SURVEYOR),
                             ("wrenfield.signoff.decision", "approve"),
                             ("wrenfield.signoff.waited_s", round(time.time() - asked, 1))):
                    sp.set_attribute(k, v)
                print(f"  {SURVEYOR} inspected the bedroom and APPROVES the close")
                for ev in agent.stream_query(user_id=HANDLER, session_id=sid, message={"role": "user", "parts": [{
                        "function_response": {"id": fc["id"], "name": fc["name"],
                                              "response": {"result": "approve", "by": SURVEYOR}}}]}):
                    for p in (ev.get("content") or {}).get("parts") or []:
                        if p.get("text"):
                            print(f"    [{ev.get('author')}] {p['text'].strip()[:200]}")
                print(f"  trace id {format(sp.get_span_context().trace_id, '032x')}")
        st = agent.get_session(user_id=HANDLER, session_id=sid)["state"]
    else:
        from google.adk.sessions import DatabaseSessionService

        from wrenfield.agents import triage
        svc = DatabaseSessionService(settings.DB_URL)
        runner = Runner(node=triage.build(), app_name=triage.APP, session_service=svc)
        s = await svc.get_session(app_name=triage.APP, user_id=HANDLER, session_id=sid)
        found = pending_pauses(s.events, names=("adk_request_input",))
        print(f"  new process: {len(found)} pause(s) waiting in PostgreSQL")
        for fc, _ in found:
            with tracer.start_as_current_span("human_signoff") as sp:
                for k, v in (("gen_ai.conversation.id", sid), ("wrenfield.signoff.by", SURVEYOR),
                             ("wrenfield.signoff.decision", "approve"),
                             ("wrenfield.signoff.waited_s", round(time.time() - asked, 1))):
                    sp.set_attribute(k, v)
                print(f"  {SURVEYOR} inspected the bedroom and APPROVES the close")
                await turn(runner, HANDLER, sid, answer(fc.id, fc.name, {"result": "approve", "by": SURVEYOR}))
                print(f"  trace id {format(sp.get_span_context().trace_id, '032x')}")
        st = (await svc.get_session(app_name=triage.APP, user_id=HANDLER, session_id=sid)).state
    keep = ("category", "job", "status", "investigate_by", "answered_by", "answered_at")
    print("  job: " + json.dumps({k: st[k] for k in keep if k in st}))
    trace.get_tracer_provider().force_flush()
    tid = format(sp.get_span_context().trace_id, "032x")
    for _ in range(12):   # fetch the sign-off trace by its id (a list by time can miss a fresh trace: chapter 26)
        time.sleep(5)
        names = trace_spans(tid)
        if names:
            break
    print(f"  sign-off trace fetched by id: {len(names)} spans: {names}")


def trace_spans(tid: str) -> list[str]:
    import urllib.request
    if PATH == "cloud":
        r = gcp.http().get(f"https://cloudtrace.googleapis.com/v1/projects/{gcp.PROJECT}/traces/{tid}")
        return [sp["name"] for sp in sorted(r.json().get("spans", []), key=lambda x: x["startTime"])] \
            if r.status_code == 200 else []
    try:
        data = json.load(urllib.request.urlopen(f"{settings.JAEGER_UI}/api/traces/{tid}"))["data"]
    except OSError:
        return []
    spans = data[0]["spans"] if data else []
    return [sp["operationName"] for sp in sorted(spans, key=lambda x: x["startTime"])]


async def policy() -> None:
    from google.adk.sessions import InMemorySessionService
    if PATH == "cloud":
        from wrenfield.rag_engine import policy_agent
        agent = policy_agent()
    else:
        from wrenfield.agents import policy_answers
        agent = policy_answers.build()
    svc = InMemorySessionService()
    runner = Runner(agent=agent, app_name="policies", session_service=svc)
    s = await svc.create_session(app_name="policies", user_id=TENANT)
    print(f"  tenant: {QUESTION}")
    await turn(runner, TENANT, s.id, text(QUESTION))


async def audit() -> None:
    rows = []
    svc, _ = services()
    for key in ("earlier_session", "call_session"):
        s = await svc.get_session(app_name=APP, user_id=TENANT, session_id=state()[key])
        rows += [{**r, "where": f"repairs line ({key.split('_')[0]})"} for r in records(s)]
    sid = state()["triage_session"]
    if PATH == "cloud":
        from google.adk.sessions import VertexAiSessionService
        eid = (settings.WORK / "cloud" / "runtime.txt").read_text().strip().split("/")[-1]
        tsvc = VertexAiSessionService(project=gcp.PROJECT, location=gcp.AGENT_REGION, agent_engine_id=eid)
        s = await tsvc.get_session(app_name="triage_app", user_id=HANDLER, session_id=sid)
    else:
        from google.adk.sessions import DatabaseSessionService
        s = await DatabaseSessionService(settings.DB_URL).get_session(app_name="triage", user_id=HANDLER,
                                                                      session_id=sid)
    rows += [{**r, "where": "triage graph"} for r in records(s)]
    for r in sorted(rows, key=lambda r: r["when"]):
        print(f"    {r['when'][5:19]}  {r['where']:22s} {r['who']:34s} {r['what'][:60]}")
    people = sorted({r["who"] for r in rows if r["who"].startswith("person:")})
    print(f"  {len(rows)} records; people who decided: {people}; records with no person named: "
          f"{sum(1 for r in rows if r['who'] == 'person:unknown')}")


if __name__ == "__main__":
    t0 = time.time()
    tracing()
    fn = {"earlier": lambda: call(EARLIER, True), "call": lambda: call(REPORT, False), "policy": policy,
          "signoff": signoff, "audit": audit}[STEP]
    asyncio.run(fn())
    trace.get_tracer_provider().force_flush()
    print(f"  step {STEP}: {time.time() - t0:.1f} s; {usage_line()}")
    _ = (USAGE, memory_line)
