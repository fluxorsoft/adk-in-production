"""The triage graph (chapters 11 and 12) packaged for Cloud Run and Agent Runtime (chapters 23 and 24).

The same workflow as the open path; only the model changes: Gemini on Vertex AI at the global endpoint. The agent
runs in a region (europe-west1 or europe-west2) where no current Gemini model is served, so the model carries its
own location. Deploy with --extra_packages wrenfield so the shared package travels with it.
"""
import os

os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")   # before wrenfield.settings sets its open-path default

from wrenfield import gcp  # noqa: E402
from wrenfield.agents import triage  # noqa: E402

root_agent = triage.build(model=gcp.model())
