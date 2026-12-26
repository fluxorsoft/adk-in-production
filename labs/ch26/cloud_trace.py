"""Chapter 26: chapter 21's trace, now into Cloud Trace (OTLP to telemetry.googleapis.com), read back by trace id.

  python labs/ch26/cloud_trace.py probe        one test span WITHOUT the gcp.project_id resource attribute
  python labs/ch26/cloud_trace.py job          the triage job: pause, a person signs off (a span of its own), resume

ADK's get_gcp_exporters gives the exporter; the resource must carry gcp.project_id, or the telemetry API answers
400 and the exporter only logs "Failed to export spans batch code: 400". Nothing else in the run looks wrong.
"""
import asyncio
import sys
import time

from wrenfield import gcp

gcp.use_vertex()

from google.adk import Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.adk.telemetry.google_cloud import get_gcp_exporters  # noqa: E402
from google.adk.telemetry.setup import maybe_set_otel_providers  # noqa: E402
from opentelemetry import trace  # noqa: E402
from opentelemetry.sdk.resources import Resource  # noqa: E402

from wrenfield.agents import triage  # noqa: E402
from wrenfield.runner import answer, text, turn, usage_line  # noqa: E402

creds = gcp.credentials()   # with a quota project: the telemetry API refuses user credentials without one
hooks = get_gcp_exporters(enable_cloud_tracing=True, google_auth=(creds, gcp.PROJECT))
exporter = hooks.span_processors[0].span_exporter
_export = exporter.export
SENT: list[tuple[int, set[str], str]] = []


def counted_export(spans):
    """The exporter's result per batch: SUCCESS or FAILURE. It never raises, so count it."""
    r = _export(spans)
    ids = {format(s.context.trace_id, "032x") for s in spans}
    SENT.append((len(spans), ids, r.name))
    print(f"    export: {len(spans)} spans, {len(ids)} trace(s) -> {r.name}")
    return r


exporter.export = counted_export


def fetch(trace_id: str) -> list[dict]:
    r = gcp.http().get(f"https://cloudtrace.googleapis.com/v1/projects/{gcp.PROJECT}/traces/{trace_id}")
    return r.json().get("spans", []) if r.status_code == 200 else []


def listed(since: float, conversation: str) -> int:
    r = gcp.http().get(f"https://cloudtrace.googleapis.com/v1/projects/{gcp.PROJECT}/traces", params={
        "startTime": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(since - 60)), "view": "COMPLETE",
        "pageSize": 100})
    return sum(1 for t in r.json().get("traces", [])
               if any(sp.get("labels", {}).get("gen_ai.conversation.id") == conversation for sp in t["spans"]))


async def job() -> None:
    svc = InMemorySessionService()
    runner = Runner(node=triage.build(model=gcp.model()), app_name=triage.APP, session_service=svc)
    s = await svc.create_session(app_name=triage.APP, user_id="call-handler-26")
    print(f"  session (gen_ai.conversation.id) {s.id}")
    start = time.time()
    _, pending = await turn(runner, "call-handler-26", s.id,
                            text("Exposed live wires are hanging from the bathroom ceiling at 14 Example Road."))
    asked = time.time()
    await asyncio.sleep(3)   # the surveyor reads the screen
    tracer = trace.get_tracer("wrenfield.people")
    for fc in pending:
        with tracer.start_as_current_span("human_signoff") as sp:
            sp.set_attribute("gen_ai.conversation.id", s.id)
            sp.set_attribute("wrenfield.signoff.by", "surveyor-07")
            sp.set_attribute("wrenfield.signoff.decision", "approve")
            sp.set_attribute("wrenfield.signoff.waited_s", round(time.time() - asked, 1))
            await turn(runner, "call-handler-26", s.id, answer(fc.id, fc.name, {"result": "approve",
                                                                                "by": "surveyor-07"}))
    trace.get_tracer_provider().force_flush()
    ids = sorted({i for _, batch, _ in SENT for i in batch})
    print(f"  trace ids logged next to the job: {[i[:12] for i in ids]}")
    for attempt in range(1, 13):
        time.sleep(5)
        got = {i: fetch(i) for i in ids}
        if all(got.values()):
            break
    print(f"  fetched by trace id after {5 * attempt} s:")
    for i, spans in got.items():
        print(f"    trace {i[:12]}: {len(spans)} spans")
        for sp in sorted(spans, key=lambda x: x["startTime"]):
            extra = {k: v for k, v in sp.get("labels", {}).items() if k.startswith("wrenfield.")}
            print(f"      {sp['name']} {extra or ''}")
    print(f"  the same traces found by listing on start time, at once: {listed(start, s.id)} of {len(ids)}")
    print(f"  {usage_line()}")


def probe() -> None:
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    provider = TracerProvider(resource=Resource.create({"service.name": "wrenfield-probe"}))   # no gcp.project_id
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    with provider.get_tracer("probe").start_as_current_span("probe"):
        pass
    print(f"  without gcp.project_id: {SENT[-1][2]} (the run itself carried on; nothing else showed the loss)")


if __name__ == "__main__":
    if sys.argv[1] == "probe":
        probe()
    else:
        maybe_set_otel_providers([hooks], otel_resource=Resource.create({
            "service.name": "wrenfield-repairs", "gcp.project_id": gcp.PROJECT}))
        asyncio.run(job())
