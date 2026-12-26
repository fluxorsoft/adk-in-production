"""An audit record per decision, built from the session's own events (chapter 18): who, what, when, which agent.

A decision is: a route the graph took, a tool call that changes something, a pause for a person, and the person's
answer. The person is named only if the answer carries who they are; a record that says "unknown" is a finding.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

CHANGING_TOOLS = {"raise_repair", "close_job", "refer_to_surveyor", "hand_to_person", "transfer_to_call_handler"}


def _ts(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec="seconds")


def records(session: Any) -> list[dict]:
    out = []
    for ev in session.events:
        base = {"when": _ts(ev.timestamp), "session": session.id, "invocation": ev.invocation_id}
        if ev.actions and ev.actions.route:
            out.append({**base, "who": f"agent:{ev.author}", "what": f"route -> {ev.actions.route}"})
        for p in (ev.content.parts if ev.content and ev.content.parts else []):
            fc, fr = p.function_call, p.function_response
            if fc and fc.name in CHANGING_TOOLS:
                out.append({**base, "who": f"agent:{ev.author}", "what": f"called {fc.name}", "args": dict(fc.args)})
            if fc and fc.name.startswith("adk_request_"):
                out.append({**base, "who": f"agent:{ev.author}", "what": f"paused for a person ({fc.name})",
                            "interrupt": fc.id})
            if fr and ev.author == "user":
                r = fr.response or {}
                out.append({**base, "who": f"person:{r.get('by', 'unknown')}",
                            "what": f"answered: {r.get('result', r)}", "interrupt": fr.id})
        delta = (ev.actions.state_delta if ev.actions else None) or {}
        if "status" in delta:
            out.append({**base, "who": f"agent:{ev.author}", "what": f"status -> {delta['status']}"})
    return out
