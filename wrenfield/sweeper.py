"""The repairs line's own time-out for pauses nobody answers (chapter 12). ADK has none.

The sweeper lists sessions, finds request calls with no response, and answers "timeout" to those older than the
limit. What "timeout" means is decided by the workflow (escalate, never close), not here.
"""
from __future__ import annotations

import time

from .runner import answer, pending_pauses, turn


async def sweep(runner, svc, app_name: str, user_id: str, limit_s: float) -> list[dict]:
    done = []
    resp = await svc.list_sessions(app_name=app_name, user_id=user_id)
    for meta in resp.sessions:
        s = await svc.get_session(app_name=app_name, user_id=user_id, session_id=meta.id)
        for fc, ts in pending_pauses(s.events, names=("adk_request_input",)):
            age = time.time() - ts
            print(f"    session {s.id[:8]} pause waiting {age:.0f} s (limit {limit_s:.0f} s)")
            if age > limit_s:
                await turn(runner, user_id, s.id, answer(fc.id, fc.name, {"result": "timeout", "by": "sweeper"}))
                done.append({"session": s.id, "waited_s": round(age)})
    return done
