"""Chapter 24: the chapter 9 repairs line with Vertex AI Memory Bank. Each step is its own process, like a phone call.

  python labs/ch24/memory_bank.py engine                 create the memory engine (default topics), save its name
  python labs/ch24/memory_bank.py topics                 one custom topic, repair_history; no managed topics
  python labs/ch24/memory_bank.py call <first|again|other> [old] [nowait]
  python labs/ch24/memory_bank.py list                   every memory, per tenant
  python labs/ch24/memory_bank.py clear                  delete every memory (before the topic change)
  python labs/ch24/memory_bank.py empty                  what an empty search query does on Memory Bank

One engine per app: app_name does NOT isolate sessions or app:/user: state inside an engine (ADK source), so the
memory engine is the repairs line's own and nothing else uses it.
"""
import asyncio
import sys
import time

from wrenfield import gcp, settings

gcp.use_vertex()

from google.adk import Runner  # noqa: E402
from google.adk.memory import VertexAiMemoryBankService  # noqa: E402
from google.adk.sessions import VertexAiSessionService  # noqa: E402

from wrenfield.agents import memory_line  # noqa: E402
from wrenfield.runner import text, turn, usage_line  # noqa: E402
from wrenfield.tools import REFERRALS  # noqa: E402

FILE = settings.WORK / "cloud" / "memory_engine.txt"
client = gcp.client()
TOPIC = {"custom_memory_topic": {
    "label": "repair_history",
    "description": ("Repairs this tenant reported: the problem, the room and the address, and whether it came back "
                    "after an earlier repair. Do NOT keep personal details such as family members, health, income "
                    "or anything not needed to fix the home.")}}


def memories() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for m in client.agent_engines.memories.list(name=FILE.read_text().strip()):
        out.setdefault((m.scope or {}).get("user_id", "?"), []).append(m.fact)
    return out


async def call(step: str, old: bool, wait: bool) -> None:
    name = FILE.read_text().strip()
    eid = name.split("/")[-1]
    svc = VertexAiSessionService(project=gcp.PROJECT, location=gcp.AGENT_REGION, agent_engine_id=eid)
    mem = VertexAiMemoryBankService(project=gcp.PROJECT, location=gcp.AGENT_REGION, agent_engine_id=eid)
    runner = Runner(agent=memory_line.build(model=gcp.model(), old=old), app_name=memory_line.APP,
                    session_service=svc, memory_service=mem)
    user, words = memory_line.STEPS[step]
    t = time.time()
    s = await svc.create_session(app_name=memory_line.APP, user_id=user)
    print(f"  [{step}, {'old' if old else 'new'} instruction] {user}: {words}\n    (session created from the "
          f"laptop in {time.time() - t:.1f} s)")
    try:
        await turn(runner, user, s.id, text(words))
    except Exception as e:   # noqa: BLE001  the turn failing is what the lab shows
        print(f"    TURN FAILED: {type(e).__name__}: {str(e)[:220]}")
    done = await svc.get_session(app_name=memory_line.APP, user_id=user, session_id=s.id)
    t = time.time()
    if wait:
        # A job or script must wait: the generate path with wait_for_completion stores the memory before it returns.
        await mem.add_events_to_memory(app_name=memory_line.APP, user_id=user, events=done.events,
                                       custom_metadata={"wait_for_completion": True})
        print(f"    memory generated and stored in {time.time() - t:.1f} s (wait_for_completion)")
    else:
        # The default: fire-and-forget. It schedules the request as a background task and returns at once; this
        # process ends straight after, so the request may never leave.
        await mem.add_session_to_memory(done)
        print(f"    add_session_to_memory returned in {time.time() - t:.1f} s; the process ends now")
    print(f"    referred to a surveyor: {REFERRALS or 'no'}\n    {usage_line()}")


def main() -> None:
    cmd = sys.argv[1]
    if cmd == "engine":
        t = time.time()
        e = client.agent_engines.create(config={"display_name": "wrenfield-memory",
                                                "description": "Wrenfield repairs line: sessions and Memory Bank"})
        FILE.parent.mkdir(exist_ok=True)
        FILE.write_text(e.api_resource.name)
        print(f"  memory engine created in {time.time() - t:.1f} s (no code, default memory topics)")
    elif cmd == "topics":
        t = time.time()
        client.agent_engines.update(name=FILE.read_text().strip(), config={
            "context_spec": {"memory_bank_config": {"customization_configs": [{"memory_topics": [TOPIC]}]}}})
        print(f"  one custom topic, repair_history (no managed topics): updated in {time.time() - t:.1f} s")
    elif cmd == "clear":
        for m in client.agent_engines.memories.list(name=FILE.read_text().strip()):
            client.agent_engines.memories.delete(name=m.name)
            print(f"  deleted: {m.fact}")
    elif cmd == "list":
        got = memories()
        for user in ("tenant-1", "tenant-2"):
            print(f"  {user}: {got.get(user, [])}")
    elif cmd == "empty":
        mem = VertexAiMemoryBankService(project=gcp.PROJECT, location=gcp.AGENT_REGION,
                                        agent_engine_id=FILE.read_text().strip().split("/")[-1])
        try:
            r = asyncio.run(mem.search_memory(app_name=memory_line.APP, user_id="tenant-1", query=""))
            print(f"  empty query: {len(r.memories)} memories, no error")
        except Exception as e:   # noqa: BLE001
            print(f"  empty query: {type(e).__name__}: {str(e)[:200]}")
    elif cmd == "call":
        flags = sys.argv[3:]
        asyncio.run(call(sys.argv[2], "old" in flags, "nowait" not in flags))


main()
