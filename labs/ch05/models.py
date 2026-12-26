"""Chapter 5: the same agent on any model, and what happens when a model is busy, capped or wrong.

  a) LiteLLM: the Gemini API through LiteLLM's own client ("any model": change one string)
  b) Ollama qwen2.5:3b on this machine's CPU, no key: a tool call, timed; first with a one-line docstring, then
     with the arguments described (small models need examples: "14", not "Example Road")
  c) FallbackModel with a REAL 429: gemini-3.6-flash's free daily cap (20 a day) is spent, so the chain moves on
  d) FallbackModel with a 503: a local stand-in that always answers 503, like the free tier at busy times; counted
  e) a misspelt model name is NOT a fallback case: 404 is the caller's mistake, and it fails the turn
"""
import asyncio
import json
import logging
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import litellm
from google.adk import Agent, Runner
from google.adk.models import FallbackModel
from google.adk.models.lite_llm import LiteLlm
from google.adk.sessions import InMemorySessionService

from wrenfield import settings
from wrenfield.runner import text, turn, usage_line
from wrenfield.tools import look_up_tenancy

INSTR = ("You take repair reports for Wrenfield Homes. Always look up the tenancy first with look_up_tenancy, then "
         "say which tenancy it is in one sentence.")
ASK = "I'm at 14 Example Road, AB1 2CD and my boiler has stopped."
BUSY_HITS = []
litellm.suppress_debug_info = True                          # no "Give Feedback / Get Help" banner on every error
os.environ.setdefault("ADK_SUPPRESS_GEMINI_LITELLM_WARNINGS", "true")


class Busy(BaseHTTPRequestHandler):
    """A stand-in for a busy model: every request gets 503. It is ours, on 127.0.0.1, and says so."""
    def do_POST(self):
        BUSY_HITS.append(time.time())
        body = json.dumps({"error": {"message": "overloaded (lab stand-in)", "type": "server_error"}}).encode()
        self.send_response(503)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def look_up_tenancy_terse(postcode: str, house_number: str) -> dict:
    """Finds the tenancy at an address. Returns the tenancy id and the block the home is in."""
    return look_up_tenancy(postcode, house_number)


async def run(model, label, tool=look_up_tenancy):
    agent = Agent(name="repairs_line", model=model, instruction=INSTR, tools=[tool])
    svc = InMemorySessionService()
    r = Runner(agent=agent, app_name="ch05", session_service=svc)
    s = await svc.create_session(app_name="ch05", user_id="tenant-1")
    print(f"\n== {label}")
    try:
        await turn(r, "tenant-1", s.id, text(ASK))
    except Exception as e:   # noqa: BLE001  (the lab shows the error a caller would get)
        print(f"    turn FAILED: {type(e).__name__}: {str(e).splitlines()[0][:200]}")


async def main():
    await run(LiteLlm(model=f"gemini/{settings.FALLBACK_MODEL}"), f"a) LiteLLM -> gemini/{settings.FALLBACK_MODEL}")
    await run(settings.ollama(), f"b1) Ollama {settings.OLLAMA_MODEL} on the CPU, no key, one-line docstring",
              tool=look_up_tenancy_terse)
    await run(settings.ollama(), "b2) the same, with the arguments described in the docstring")
    await run(FallbackModel(models=[settings.ollama(), settings.MODEL]), "b3) the same through FallbackModel: "
              "Ollama first, nothing fails, so the chain never moves on")
    await run(FallbackModel(models=["gemini-3.6-flash", settings.MODEL]),
              f"c) gemini-3.6-flash (daily cap spent) -> {settings.MODEL}")
    threading.Thread(target=HTTPServer(("127.0.0.1", 9999), Busy).serve_forever, daemon=True).start()
    busy = LiteLlm(model="openai/busy-model", api_base="http://127.0.0.1:9999/v1", api_key="none", num_retries=0)
    await run(FallbackModel(models=[busy, settings.MODEL]), f"d) a model answering 503 -> {settings.MODEL}")
    print(f"    the busy model was tried {len(BUSY_HITS)} times in that one turn")
    # ADK logs a failed node with its full traceback (and a harmless ModuleNotFoundError for an optional
    # OpenTelemetry module inside it); the lab keeps only the error the caller gets.
    logging.getLogger("google_adk").setLevel(logging.CRITICAL)
    await run(FallbackModel(models=["gemini-3.5-flash-litee", settings.MODEL]),
              f"e) misspelt 'gemini-3.5-flash-litee' -> {settings.MODEL}")
    print("\n" + usage_line())


asyncio.run(main())
