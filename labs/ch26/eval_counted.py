"""Chapter 26: run `adk eval` in this process and count every model call it makes, agent and judge apart.

  python labs/ch26/eval_counted.py <adk eval arguments...>

A request that offers tools is the agent's; one without tools is the judge's (the hallucination judge has none).
Prints calls, tokens (thinking included) and seconds per role at the end.
"""
import sys
import time
from collections import Counter

from wrenfield import gcp

gcp.use_vertex()

from google.adk.cli.cli_tools_click import main  # noqa: E402
from google.adk.models.google_llm import Gemini  # noqa: E402

COUNT: dict[str, Counter] = {"agent": Counter(), "judge": Counter()}
_orig = Gemini.generate_content_async


async def counted(self, llm_request, stream: bool = False):
    role = "agent" if (llm_request.config and llm_request.config.tools) else "judge"
    t = time.time()
    async for r in _orig(self, llm_request, stream):
        um = r.usage_metadata
        if um and not r.partial:
            c = COUNT[role]
            c["calls"] += 1
            c["in"] += um.prompt_token_count or 0
            c["out"] += um.candidates_token_count or 0
            c["thinking"] += um.thoughts_token_count or 0
            c["seconds"] += time.time() - t
        yield r


Gemini.generate_content_async = counted
t0 = time.time()
try:
    main(sys.argv[1:], standalone_mode=False)
except SystemExit:
    pass
except Exception as e:   # noqa: BLE001  a failed case is an exception in adk eval; the counts still matter
    print(f"  (adk eval: {type(e).__name__}: {str(e)[:160]})")
print(f"\n  wall time {time.time() - t0:.0f} s")
for role, c in COUNT.items():
    print(f"  the {role} made {c['calls']} model calls: in {c['in']}, out {c['out']}, thinking {c['thinking']}, "
          f"{c['seconds']:.0f} s in calls")
