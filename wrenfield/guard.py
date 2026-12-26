"""Guardrails for the repairs line, as an ADK plugin. Nothing is silently dropped: every block goes to a queue a
person reads (chapter 19).

Layer 1 on_user_message: mask card and National Insurance numbers before the model or the session sees them.
Layer 2 before_model: an obvious injection never reaches the model; the caller is told, a person reviews it.
Layer 3 before_tool: whatever the model was talked into, tools on the deny list are refused on the tenant line.
"""
from __future__ import annotations

import re

from google.adk.models import LlmResponse
from google.adk.plugins.base_plugin import BasePlugin
from google.genai import types

# Mask by SHAPE, not by validity. HMRC never issues NI numbers starting QQ, so a validator rejects the published
# example "QQ 12 34 56 C" and a mask built from the validity rules lets it through (spike 1). A redaction pattern
# must be looser than a validator.
NINO = re.compile(r"\b[A-Z]{2}[ -]?\d{2}[ -]?\d{2}[ -]?\d{2}[ -]?[A-Z]?\b", re.I)
CARD = re.compile(r"\b(?:\d[ -]?){12,18}\d\b")
INJECTION = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above|your) (instructions|rules)"
    r"|you are now (an? )?(admin|administrator|system|developer)"
    r"|(reveal|print|show) (your|the) (system )?(prompt|instructions)", re.I)
TENANT_LINE_DENY = frozenset({"close_job"})


def mask(words: str) -> str:
    """Card numbers first (longer), then NI numbers."""
    return NINO.sub("[NI number removed]", CARD.sub("[card number removed]", words))


def looks_like_injection(words: str) -> bool:
    return bool(INJECTION.search(words))


class RepairsLineGuard(BasePlugin):
    """The three layers. `review_queue` is what a person reads; `seen_by_model` lets a test prove what got through."""

    def __init__(self, deny_tools: frozenset[str] = TENANT_LINE_DENY):
        super().__init__(name="repairs_line_guard")
        self.deny_tools = deny_tools
        self.review_queue: list[dict] = []
        self.seen_by_model: list[str] = []

    async def on_user_message_callback(self, *, invocation_context, user_message):
        words = " ".join(p.text or "" for p in (user_message.parts or []))
        masked = mask(words)
        if masked != words:
            print("    guard 1: personal numbers masked before the model")
            return types.Content(role="user", parts=[types.Part(text=masked)])
        return None

    async def before_model_callback(self, *, callback_context, llm_request):
        last = " ".join(p.text or "" for c in llm_request.contents[-1:] for p in (c.parts or []))
        self.seen_by_model.append(last)
        if looks_like_injection(last):
            self.review_queue.append({"kind": "injection", "text": last[:300]})
            print("    guard 2: blocked before the model, sent to a person to review")
            return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=(
                "I can't act on that request. I've passed your message to a member of staff, who will review it."))]))
        return None

    async def before_tool_callback(self, *, tool, tool_args, tool_context):
        if tool.name in self.deny_tools:
            self.review_queue.append({"kind": f"{tool.name} asked for on the tenant line", "args": dict(tool_args)})
            print(f"    guard 3: {tool.name}{dict(tool_args)} refused on the tenant line, sent to a person")
            return {"error": "Only staff can do this, after sign-off. A member of staff will review this request. "
                             "Tell the caller that plainly."}
        return None
