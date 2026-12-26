"""Chapter 23: find the agent deployed to Agent Runtime, list what it offers, and send it one report.

  python labs/ch23/runtime_check.py find "<display name>"   save the engine's resource name to out/cloud/runtime.txt
  python labs/ch23/runtime_check.py try "<report>"           one report, run to the surveyor's pause
"""
import sys
import time

from wrenfield import gcp, settings

STATE = settings.WORK / "cloud"
STATE.mkdir(exist_ok=True)
client = gcp.client()

if sys.argv[1] == "find":
    found = [e for e in client.agent_engines.list() if e.api_resource.display_name == sys.argv[2]]
    print(f"  engines named {sys.argv[2]!r} in {gcp.AGENT_REGION}: {len(found)}")
    e = found[0].api_resource
    (STATE / "runtime.txt").write_text(e.name)
    spec = e.spec
    who = spec.service_account or "default (the shared Reasoning Engine service agent)"
    print(f"  {e.name}\n  runtime identity: {who}")
    print(f"  methods: {sorted({m.get('name') for m in (spec.class_methods or [])})}")
elif sys.argv[1] == "try":
    agent = client.agent_engines.get(name=(STATE / "runtime.txt").read_text().strip())
    t = time.time()
    s = agent.create_session(user_id="call-handler-1")
    print(f"  session {s['id']} (create: {time.time() - t:.1f} s)")
    t = time.time()
    for ev in agent.stream_query(user_id="call-handler-1", session_id=s["id"],
                                 message={"role": "user", "parts": [{"text": sys.argv[2]}]}):
        for p in (ev.get("content") or {}).get("parts") or []:
            if p.get("text"):
                print(f"    [{ev.get('author')}] {p['text'].strip()[:200]}")
            if p.get("function_call"):
                print(f"    [{ev.get('author')}] call {p['function_call']['name']} (stream_query keys are snake_case)")
    print(f"    ({time.time() - t:.1f} s to the pause)")
