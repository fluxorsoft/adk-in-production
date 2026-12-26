"""Chapter 16: why does Block C keep getting mould? Three researchers in parallel, one synthesis, then a surveyor
reviews the findings. Research is advice for a person; any works order is raised by a person."""
import asyncio
import re
import time

from google.adk import Runner
from google.adk.sessions import InMemorySessionService

from wrenfield.agents import research
from wrenfield.runner import answer, text, turn, usage_line

BLAME = re.compile(r"lifestyle|tenants? (should|must|need to)|drying (clothes|washing)|tenant behaviou?r", re.I)


async def main():
    svc = InMemorySessionService()
    r = Runner(node=research.build(), app_name="block_c", session_service=svc)
    s = await svc.create_session(app_name="block_c", user_id="asset-team")
    t0 = time.time()
    _, pending = await turn(r, "asset-team", s.id, text("Why does Block C keep getting mould?"), quiet=True)
    s = await svc.get_session(app_name="block_c", user_id="asset-team", session_id=s.id)
    findings = str(s.state.get("findings"))
    print(f"  researchers in parallel: {s.state.get('research_seconds')} s; to the surveyor's review: "
          f"{time.time() - t0:.1f} s")
    print("\n--- findings for the surveyor ---\n" + findings[:3500])
    hits = BLAME.findall(findings)
    print(f"\n--- check: words that put it on tenants: {hits or 'none'}")
    print(f"--- waiting for the surveyor: {len(pending)}")
    for fc in pending:
        await turn(r, "asset-team", s.id, answer(fc.id, fc.name, {
            "result": "accept, but check C7: north-facing with a working fan and 3 reports, so the cold bridge "
                      "alone may explain it", "by": "surveyor-07"}))
    s = await svc.get_session(app_name="block_c", user_id="asset-team", session_id=s.id)
    print(f"--- recorded: {s.state.get('surveyor_review')}")
    print(usage_line())


asyncio.run(main())
