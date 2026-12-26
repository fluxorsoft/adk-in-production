"""Settings for the labs: the Gemini API key, the model chain for the free tier, and the local services.

The key is read from the first of: the environment, `.env` in the repo root, `~/.env.aistudio`. It is never printed.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parents[1]
for _env in (REPO / ".env", Path.home() / ".env.aistudio"):
    if _env.exists():
        load_dotenv(_env, override=False)
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "FALSE")
# With both GEMINI_API_KEY and GOOGLE_API_KEY set, google-genai warns and uses GOOGLE_API_KEY. Keep one.
if os.environ.get("GEMINI_API_KEY") and os.environ.get("GOOGLE_API_KEY"):
    os.environ.pop("GOOGLE_API_KEY")

MODEL = os.environ.get("WRENFIELD_MODEL", "gemini-3.5-flash-lite")
FALLBACK_MODEL = os.environ.get("WRENFIELD_FALLBACK_MODEL", "gemini-3.1-flash-lite")
OLLAMA_MODEL = os.environ.get("WRENFIELD_OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_BASE = os.environ.get("OLLAMA_BASE", "http://127.0.0.1:11434")
# The judge and the simulated tenant run on a different model from the agent (chapter 20).
JUDGE_MODEL = os.environ.get("WRENFIELD_JUDGE_MODEL", "gemini-3.1-flash-lite")

PG_PASSWORD = os.environ.get("WRENFIELD_PG_PASSWORD", "lab-only")
PG_DSN = f"postgresql://wrenfield:{PG_PASSWORD}@127.0.0.1:5432/repairs"
DB_URL = f"postgresql+asyncpg://wrenfield:{PG_PASSWORD}@127.0.0.1:5432/repairs"   # ADK sessions
JAEGER_UI = "http://127.0.0.1:16686"
OTLP_TRACES = "http://127.0.0.1:4318/v1/traces"
KEYCLOAK = "http://127.0.0.1:8180"
KEYCLOAK_ADMIN_PASSWORD = os.environ.get("WRENFIELD_KC_ADMIN_PASSWORD", "lab-only")

EMBED_MODEL = os.environ.get("WRENFIELD_EMBED_MODEL", "gemini-embedding-2")
EMBED_DIM = 768
WORK = Path(os.environ.get("WRENFIELD_WORK", REPO / "out"))   # git-ignored: memory databases, audio, eval results
try:
    WORK.mkdir(exist_ok=True)
except OSError:
    # A container runs as a user that cannot write next to the code (Cloud Run: "Permission denied: '/app/out'",
    # build log, chapter 23). Importing the package must never fail for a folder only the labs use.
    import tempfile
    WORK = Path(tempfile.gettempdir()) / "wrenfield"
    WORK.mkdir(exist_ok=True)


def has_key() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


def ollama():
    """The local model through LiteLLM: no key, no internet, slow on a CPU."""
    from google.adk.models.lite_llm import LiteLlm
    return LiteLlm(model=f"ollama_chat/{OLLAMA_MODEL}", api_base=OLLAMA_BASE)


def model_chain(with_ollama: bool = False):
    """The free-tier chain: MODEL, then FALLBACK_MODEL (only 429 and 5xx move on), then Ollama if asked.

    Without a key, Ollama alone.
    """
    from google.adk.models import FallbackModel
    if not has_key():
        return ollama()
    models: list = [MODEL, FALLBACK_MODEL]
    if with_ollama:
        models.append(ollama())
    return FallbackModel(models=models)


def chain_config():
    """A GenerateContentConfig for agents on the fallback chain that `adk eval` runs (chapters 20 and 29).

    `adk eval` adds a plugin (EnsureRetryOptionsPlugin) that gives every model request 7 attempts with backoff
    from 5 s to 120 s, retrying 429s, unless the request already has retry options. On a daily free-tier cap that
    is about 4.5 minutes of retries per model call before FallbackModel sees the 429 and moves on (build log,
    chapter 29). These options never retry a 429, so the chain moves on at once; a 5xx (the free tier's 503 and 504)
    is tried twice more on the same model first. The 90 s timeout ends a free-tier request that never answers (seen
    in the same run: one request waited over six minutes) with an error, not a hang.
    """
    from google.genai import types
    return types.GenerateContentConfig(http_options=types.HttpOptions(
        timeout=90_000,
        retry_options=types.HttpRetryOptions(attempts=3, initial_delay=2.0, http_status_codes=[500, 502, 503, 504])))


_CLIENT = None


def client():
    """One google-genai client for the process. A genai.Client() made inline can be garbage-collected during a call,
    which closes its HTTP client ("Cannot send a request, as the client has been closed"; build log, chapter 9)."""
    global _CLIENT
    if _CLIENT is None:
        from google import genai
        from google.genai import types
        # No timeout by default: a stalled free-tier request would wait for ever (build log, chapter 29).
        _CLIENT = genai.Client(http_options=types.HttpOptions(timeout=60_000, retry_options=types.HttpRetryOptions(
            attempts=3, initial_delay=2.0, http_status_codes=[429, 500, 502, 503, 504])))
    return _CLIENT


FALLBACK_CODES = {429, 500, 502, 503, 504}


def generate(contents, config=None, models: tuple[str, ...] | None = None):
    """A direct model call (outside an agent) with the same chain as the agents: only 429 and 5xx move on.

    ADK's FallbackModel covers agents; helper calls such as memory extraction need their own (a 503 "high demand"
    from the free tier broke the first memory run, chapter 9).
    """
    from google.genai import errors
    last = None
    for m in models or (MODEL, FALLBACK_MODEL):
        try:
            return client().models.generate_content(model=m, contents=contents, config=config)
        except errors.APIError as e:
            if e.code not in FALLBACK_CODES:
                raise
            print(f"    ({m} answered {e.code}; trying the next model)")
            last = e
    raise last
