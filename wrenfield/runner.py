"""Helpers every lab uses: build a message, answer a pause, run one turn and print what came back.

`turn` also adds up the tokens each model call reports (usage metadata on the events), so every lab can print what
it spent (chapter 22).
"""
from __future__ import annotations

import time
from collections import Counter
from typing import Any, Iterable

from google.genai import types

PAUSE_CALLS = ("adk_request_input", "adk_request_confirmation", "adk_request_credential")
USAGE: Counter = Counter()


def text(msg: str) -> types.Content:
    return types.Content(role="user", parts=[types.Part(text=msg)])


def answer(call_id: str, name: str, response: dict) -> types.Content:
    """The person's answer to a pause: a function response with the same id as the request."""
    return types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
        id=call_id, name=name, response=response))])


def count_usage(ev: Any) -> None:
    um = getattr(ev, "usage_metadata", None)
    if um is None:
        return
    USAGE["model_calls"] += 1
    USAGE["input_tokens"] += um.prompt_token_count or 0
    USAGE["output_tokens"] += um.candidates_token_count or 0
    USAGE["thinking_tokens"] += getattr(um, "thoughts_token_count", 0) or 0
    USAGE["total_tokens"] += um.total_token_count or 0


def usage_line() -> str:
    u = USAGE
    return (f"tokens: {u['model_calls']} model calls, input {u['input_tokens']}, output {u['output_tokens']}, "
            f"thinking {u['thinking_tokens']}, total {u['total_tokens']}")


async def turn(runner, user_id: str, session_id: str, message, quiet: bool = False, **kw):
    """Run one turn. Returns (texts, pending): what was said, and the pauses now waiting for a person."""
    t0 = time.time()
    texts, pending = [], []
    async for ev in runner.run_async(user_id=user_id, session_id=session_id, new_message=message, **kw):
        count_usage(ev)
        if ev.actions and ev.actions.route and not quiet:
            print(f"    [{ev.author}] route -> {ev.actions.route}")
        for p in (ev.content.parts if ev.content and ev.content.parts else []):
            if p.text and not getattr(p, "thought", False):
                texts.append(p.text)
                if not quiet:
                    print(f"    [{ev.author}] {p.text.strip()[:400]}")
            if p.function_call:
                fc = p.function_call
                if not quiet:
                    print(f"    [{ev.author}] call {fc.name}({str(fc.args)[:200]})")
                if fc.name in PAUSE_CALLS:
                    pending.append(fc)
            if p.function_response and not quiet:
                print(f"    [{ev.author}] result {p.function_response.name}: {str(p.function_response.response)[:200]}")
    print(f"    ({time.time() - t0:.1f} s)")
    return texts, pending


def _get(obj: Any, *names: str) -> Any:
    """Read a field by any of its spellings, from an object or a dict (snake_case or camelCase JSON)."""
    for n in names:
        if isinstance(obj, dict):
            if n in obj:
                return obj[n]
        elif getattr(obj, n, None) is not None:
            return getattr(obj, n)
    return None


def pending_pauses(events: Iterable[Any], names: tuple[str, ...] = PAUSE_CALLS) -> list[tuple[Any, float]]:
    """Pauses still waiting for a person: a request call with no response of the same id yet.

    Works on ADK Event objects and on their JSON (a REST API may return camelCase: functionCall, functionResponse).
    A client that reads only one spelling finds no pause at all, and the person sees "nothing to sign" (chapter 12).
    """
    asked, done = {}, set()
    for ev in events:
        content = _get(ev, "content")
        for p in (_get(content, "parts") or []) if content else []:
            fc = _get(p, "function_call", "functionCall")
            fr = _get(p, "function_response", "functionResponse")
            if fc is not None and _get(fc, "name") in names:
                asked[_get(fc, "id")] = (fc, _get(ev, "timestamp") or 0.0)
            if fr is not None:
                done.add(_get(fr, "id"))
    return [v for k, v in asked.items() if k not in done]
