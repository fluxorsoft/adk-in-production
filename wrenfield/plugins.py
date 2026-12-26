"""Small plugins for the labs: one that shows every callback point as it fires (chapter 8)."""
from __future__ import annotations

import time

from google.adk.plugins.base_plugin import BasePlugin


class CallbackTracer(BasePlugin):
    """Prints the six agent, model and tool callback points (and the run's start and end) in the order ADK calls
    them. A plugin sees every agent, model call and tool in the App; returning None lets everything carry on."""

    def __init__(self):
        super().__init__(name="callback_tracer")
        self.t0 = time.time()
        self.seen: list[str] = []

    def _say(self, point: str, detail: str = "") -> None:
        self.seen.append(point)
        print(f"    +{time.time() - self.t0:5.2f}s  {point:22s} {detail}")

    async def before_run_callback(self, *, invocation_context):
        self.t0 = time.time()
        self._say("before_run", f"invocation {invocation_context.invocation_id[:10]}...")

    async def before_agent_callback(self, *, agent, callback_context):
        self._say("before_agent", agent.name)

    async def before_model_callback(self, *, callback_context, llm_request):
        self._say("before_model", f"{len(llm_request.contents)} contents, {len(llm_request.tools_dict)} tools")

    async def after_model_callback(self, *, callback_context, llm_response):
        parts = llm_response.content.parts if llm_response.content and llm_response.content.parts else []
        what = ", ".join(f"call {p.function_call.name}" if p.function_call else "text" for p in parts)
        um = llm_response.usage_metadata
        self._say("after_model", f"{what}; tokens in {um.prompt_token_count if um else '?'}")

    async def before_tool_callback(self, *, tool, tool_args, tool_context):
        self._say("before_tool", f"{tool.name}({tool_args})")

    async def after_tool_callback(self, *, tool, tool_args, tool_context, result):
        self._say("after_tool", f"{tool.name} -> {str(result)[:80]}")

    async def after_agent_callback(self, *, agent, callback_context):
        self._say("after_agent", agent.name)

    async def after_run_callback(self, *, invocation_context):
        self._say("after_run")
