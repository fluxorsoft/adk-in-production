"""The kill switch (chapter 28): one setting the duty manager turns on, read before EVERY model call and EVERY tool
call, never cached, so it takes effect mid-conversation without a redeploy.

When it is on, the agent takes no action (no tool runs, so no job is raised or closed) and every conversation gets
the same fixed message and goes to a person. Nothing is dropped: each conversation it stops, with the tenant's words
(card and NI numbers masked) and any action it refused, is written to a hand-over queue a person works through.

The switch is on when the environment variable WRENFIELD_KILL_SWITCH is "on", or when the flag file exists
(WRENFIELD_KILL_SWITCH_FILE, by default out/kill_switch). A file suits several processes on one machine; in a
deployment, point it at something every instance reads (a mounted file, or replace `is_on` with a lookup).
"""
from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path

from google.adk.models import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.genai import types

from . import settings
from .guard import mask

MESSAGE = ("Our automated service is paused right now, so I can't raise or change a repair. A member of the "
           "Wrenfield Homes team has your message and will call you back today. If you smell gas or anyone is in "
           "danger, leave the property and call the national gas emergency number or 999 now.")


def flag_file() -> Path:
    return Path(os.environ.get("WRENFIELD_KILL_SWITCH_FILE") or settings.WORK / "kill_switch")


def queue_file() -> Path:
    return Path(os.environ.get("WRENFIELD_HANDOVER_QUEUE") or settings.WORK / "handovers.jsonl")


def is_on() -> bool:
    return os.environ.get("WRENFIELD_KILL_SWITCH", "").lower() == "on" or flag_file().exists()


def switch(on: bool, by: str, why: str = "") -> None:
    """Turn the switch on or off with a name and a reason (the file holds them, for the audit)."""
    f = flag_file()
    if on:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"on_by": by, "why": why, "at": datetime.now(UTC).isoformat(timespec="seconds")}),
                     encoding="utf-8")
    else:
        f.unlink(missing_ok=True)


def handovers() -> list[dict]:
    q = queue_file()
    return [json.loads(x) for x in q.read_text(encoding="utf-8").splitlines() if x] if q.exists() else []


class KillSwitch(BasePlugin):
    """Put it FIRST in the plugin list, so nothing else runs a model or a tool while the switch is on."""

    def __init__(self):
        super().__init__(name="kill_switch")
        self._queued: set[str] = set()   # one hand-over per invocation, however many calls it stops

    def _hand_over(self, ctx, why: str, refused: dict | None = None) -> None:
        inv = ctx.invocation_id
        if inv in self._queued and not refused:
            return
        self._queued.add(inv)
        words = " ".join(p.text or "" for p in (ctx.user_content.parts or [])) if ctx.user_content else ""
        entry = {"at": datetime.now(UTC).isoformat(timespec="seconds"), "app": ctx.session.app_name,
                 "user": ctx.user_id, "session": ctx.session.id, "invocation": inv, "tenant_said": mask(words),
                 "why": why}
        if refused:
            entry["refused_action"] = refused
        q = queue_file()
        q.parent.mkdir(parents=True, exist_ok=True)
        with q.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")

    async def before_model_callback(self, *, callback_context, llm_request):
        if not is_on():
            return None
        self._hand_over(callback_context, "kill switch on")
        return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=MESSAGE)]))

    async def before_tool_callback(self, *, tool, tool_args, tool_context):
        if not is_on():
            return None
        self._hand_over(tool_context, "kill switch on: action refused", {"tool": tool.name, "args": tool_args})
        return {"error": "The kill switch is on: no action was taken. Tell the tenant a member of staff will call "
                         "them back today."}


def main(argv: list[str]) -> None:
    """python -m wrenfield.killswitch on|off|status|queue [--by NAME] [--why TEXT]"""
    import argparse
    a = argparse.ArgumentParser(prog="python -m wrenfield.killswitch")
    a.add_argument("cmd", choices=["on", "off", "status", "queue"])
    a.add_argument("--by", default="")
    a.add_argument("--why", default="")
    a = a.parse_args(argv)
    if a.cmd in ("on", "off"):
        if not a.by:
            raise SystemExit("--by NAME is required: the audit needs to know who switched it")
        switch(a.cmd == "on", a.by, a.why)
    if a.cmd == "queue":
        for h in handovers():
            print(f"  {h['at']}  {h['user']}  {h['why']}: {h['tenant_said'][:90]}"
                  + (f"  refused {h['refused_action']['tool']}({h['refused_action']['args']})"
                     if "refused_action" in h else ""))
        return
    f = flag_file()
    print(f"  kill switch {'ON' if is_on() else 'off'}" + (f" ({f.read_text(encoding='utf-8')})" if f.exists() else ""))


if __name__ == "__main__":
    import sys
    main(sys.argv[1:])
