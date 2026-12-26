"""Chapter 21: one trace per call, into Jaeger. A job that pauses for a person is two calls, so two traces; they share
gen_ai.conversation.id (the ADK session id). The person is not in the trace unless you put them there.

  python labs/ch21/traces.py start "<report>"                 run to the surveyor's pause (one process)
  python labs/ch21/traces.py answer <id> <decision> <by> [--no-span]   a person answers (another process)
  python labs/ch21/traces.py show <id>                        ask Jaeger for every trace of that conversation
"""
import asyncio
import json
import os
import sys
import time
import urllib.parse
import urllib.request

from wrenfield import settings

# Jaeger takes OTLP traces but has no OTLP logs endpoint: set ONLY the traces endpoint, or every run logs
# "Failed to export logs batch code: 404" (spike 1).
os.environ.setdefault("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", settings.OTLP_TRACES)
os.environ.setdefault("OTEL_SERVICE_NAME", "wrenfield-repairs")

from google.adk import Runner  # noqa: E402
from google.adk.sessions import DatabaseSessionService  # noqa: E402
from google.adk.telemetry.setup import maybe_set_otel_providers  # noqa: E402
from opentelemetry import trace  # noqa: E402

from wrenfield.agents import triage  # noqa: E402
from wrenfield.runner import answer, pending_pauses, text, turn, usage_line  # noqa: E402

USER = "call-handler-21"
maybe_set_otel_providers()


def jaeger(sid):
    q = urllib.parse.urlencode({"service": "wrenfield-repairs", "limit": 20, "lookback": "1h",
                                "tags": json.dumps({"gen_ai.conversation.id": sid})})
    return json.load(urllib.request.urlopen(f"{settings.JAEGER_UI}/api/traces?{q}"))["data"]


async def main():
    svc = DatabaseSessionService(settings.DB_URL)
    runner = Runner(node=triage.build(), app_name=triage.APP, session_service=svc)
    cmd = sys.argv[1]
    if cmd == "start":
        s = await svc.create_session(app_name=triage.APP, user_id=USER)
        print(f"  session {s.id}")
        await turn(runner, USER, s.id, text(sys.argv[2]), quiet=True)
    elif cmd == "answer":
        sid, decision, by = sys.argv[2:5]
        s = await svc.get_session(app_name=triage.APP, user_id=USER, session_id=sid)
        for fc, asked_ts in pending_pauses(s.events, names=("adk_request_input",)):
            msg = answer(fc.id, fc.name, {"result": decision, "by": by})
            if "--no-span" in sys.argv:
                print(f"  {by} answers {decision!r} (no span for the person)")
                await turn(runner, USER, sid, msg, quiet=True)
                continue
            # The person, on purpose: who, what, after how long, which pause. The resumed workflow runs inside it.
            with trace.get_tracer("wrenfield.people").start_as_current_span("human_signoff") as sp:
                sp.set_attribute("gen_ai.conversation.id", sid)
                sp.set_attribute("wrenfield.signoff.by", by)
                sp.set_attribute("wrenfield.signoff.decision", decision)
                sp.set_attribute("wrenfield.signoff.waited_s", round(time.time() - asked_ts, 1))
                sp.set_attribute("wrenfield.interrupt_id", fc.id)
                print(f"  {by} answers {decision!r} inside a human_signoff span")
                await turn(runner, USER, sid, msg, quiet=True)
    elif cmd == "show":
        sid = sys.argv[2]
        data = []
        for _ in range(10):  # Jaeger indexes a moment after the export
            data = jaeger(sid)
            if len(data) >= 2:
                break
            time.sleep(1)
        print(f"  Jaeger: {len(data)} trace(s) with gen_ai.conversation.id = {sid[:8]}...")
        for t in sorted(data, key=lambda t: min(sp["startTime"] for sp in t["spans"])):
            spans = sorted(t["spans"], key=lambda sp: sp["startTime"])
            secs = (max(sp["startTime"] + sp["duration"] for sp in spans) - spans[0]["startTime"]) / 1e6
            print(f"  trace {t['traceID'][:12]}: {len(spans)} spans, {secs:.2f} s")
            for sp in spans:
                tags = {g["key"]: g["value"] for g in sp["tags"]}
                extra = {k.split(".")[-1]: v for k, v in tags.items() if k.startswith("wrenfield.")}
                tok = {k.split(".")[-1]: v for k, v in tags.items() if k.startswith("gen_ai.usage.")}
                print(f"      {sp['operationName'][:48]:48} {extra or ''}{tok or ''}")
            person = any(sp["operationName"] == "human_signoff" for sp in spans)
            print(f"      a person in this trace: {'yes' if person else 'no'}")
        return
    trace.get_tracer_provider().force_flush()
    print("  " + usage_line())


asyncio.run(main())
