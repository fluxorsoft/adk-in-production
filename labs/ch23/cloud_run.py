"""Chapter 23: the triage graph as a Cloud Run service (ADK's API server), called over HTTPS with an identity token.

  python labs/ch23/cloud_run.py start "<report>"         create a session, run to the surveyor's pause
  python labs/ch23/cloud_run.py answer <id> <decision>    a person answers (approve | reject), from a new process
  python labs/ch23/cloud_run.py show <id>                 the job's state, read back from the service

Needs RUN_URL (the service URL) and RUN_TOKEN (gcloud auth print-identity-token). The token is never printed.
The service keeps sessions in memory: they live as long as the instance does (see run.sh, the new revision).
"""
import json
import os
import sys
import time

import requests

from wrenfield.runner import pending_pauses

URL, APP, USER = os.environ["RUN_URL"].rstrip("/"), "triage_app", "call-handler-1"
H = {"Authorization": f"Bearer {os.environ['RUN_TOKEN']}", "Content-Type": "application/json"}
KEEP = ("category", "job", "status", "surveyor_answer", "answered_by", "make_safe_by", "investigate_by")


def run(session_id: str, message: dict) -> list[dict]:
    t = time.time()
    r = requests.post(f"{URL}/run", headers=H, timeout=300, json={
        "appName": APP, "userId": USER, "sessionId": session_id, "newMessage": message})
    r.raise_for_status()
    events = r.json()
    for ev in events:
        for p in (ev.get("content") or {}).get("parts") or []:
            if p.get("text"):
                print(f"    [{ev.get('author')}] {p['text'].strip()[:200]}")
            if p.get("functionCall"):
                print(f"    [{ev.get('author')}] call {p['functionCall']['name']}")
    print(f"    POST /run: {len(events)} events in {time.time() - t:.1f} s (keys are camelCase: "
          f"{sorted({k for ev in events for p in (ev.get('content') or {}).get('parts') or [] for k in p})})")
    return events


def get_session(sid: str) -> requests.Response:
    return requests.get(f"{URL}/apps/{APP}/users/{USER}/sessions/{sid}", headers=H, timeout=60)


cmd = sys.argv[1]
if cmd == "start":
    t = time.time()
    r = requests.post(f"{URL}/apps/{APP}/users/{USER}/sessions", headers=H, json={}, timeout=300)
    r.raise_for_status()
    sid = r.json()["id"]
    print(f"  session {sid} (create: {time.time() - t:.1f} s, HTTP {r.status_code})")
    run(sid, {"role": "user", "parts": [{"text": sys.argv[2]}]})
    s = get_session(sid).json()
    print(f"  pauses waiting (read from the camelCase JSON): {len(pending_pauses(s['events']))}")
elif cmd == "answer":
    sid, decision = sys.argv[2], sys.argv[3]
    s = get_session(sid).json()
    for fc, _ in pending_pauses(s["events"], names=("adk_request_input",)):
        print(f"  surveyor-07 answers {decision!r} (a new process)")
        run(sid, {"role": "user", "parts": [{"functionResponse": {
            "id": fc["id"], "name": fc["name"], "response": {"result": decision, "by": "surveyor-07"}}}]})
elif cmd == "show":
    r = get_session(sys.argv[2])
    if r.status_code != 200:
        print(f"  GET session: HTTP {r.status_code} {r.text[:160]}")
    else:
        st = r.json().get("state", {})
        print("  " + json.dumps({k: st[k] for k in KEEP if k in st}),
              f"| waiting: {len(pending_pauses(r.json()['events'], names=('adk_request_input',)))}")
