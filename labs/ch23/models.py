"""Chapter 23: Gemini on Vertex AI. The global endpoint, the models it serves, and the region trap.

  python labs/ch23/models.py

Every model on the global endpoint answers one short prompt; then the same models are asked for in europe-west1 (the
agent's region) to show why the model needs its own location.
"""
import time

from wrenfield import gcp

gcp.use_vertex()

from google import genai  # noqa: E402
from google.genai import errors  # noqa: E402

MODELS = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
PROMPT = "In one sentence: why does a cold wall get mould?"

for location in ("global", gcp.AGENT_REGION, gcp.DATA_REGION):
    client = genai.Client(vertexai=True, project=gcp.PROJECT, location=location)
    print(f"\n== location {location}")
    for m in MODELS:
        t = time.time()
        try:
            r = client.models.generate_content(model=m, contents=PROMPT)
            um = r.usage_metadata
            print(f"  {m:24s} {time.time() - t:4.1f} s  served as {r.model_version}; in {um.prompt_token_count}, "
                  f"out {um.candidates_token_count}, thinking {um.thoughts_token_count or 0}")
            if m == MODELS[0]:
                print(f"    {r.text.strip()[:200]}")
        except errors.APIError as e:
            print(f"  {m:24s} {time.time() - t:4.1f} s  {e.code} {e.status}: {str(e.message)[:110]}")

print(f"\nThe agent runs in {gcp.AGENT_REGION}; its model is called at location '{gcp.MODEL_LOCATION}'. "
      "Two separate choices (wrenfield.gcp.model).")
