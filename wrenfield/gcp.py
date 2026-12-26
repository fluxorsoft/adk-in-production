"""Google Cloud settings for Part 6 (chapters 23 to 26) and chapter 30.

Three regions, chosen on purpose and printed by every lab:
* the agent's region (Agent Runtime, Sessions, Memory Bank): europe-west1;
* the model's location: `global`. No current Gemini model is served in europe-west1 (each answers 404 there), so the
  model gets its own location, separate from the agent's region (chapter 23);
* the data region for London-only services (Cloud Run, Model Armor, DLP templates): europe-west2;
* RAG Engine Serverless mode: us-central1, the only region it offers to a new project (chapter 25).

Credentials: Application Default Credentials (`gcloud auth application-default login`, or a service account on
Cloud Run and Agent Runtime). Set GOOGLE_CLOUD_PROJECT to your project id.
"""
from __future__ import annotations

import os

PROJECT = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
AGENT_REGION = os.environ.get("WRENFIELD_AGENT_REGION", "europe-west1")
MODEL_LOCATION = "global"
DATA_REGION = os.environ.get("WRENFIELD_DATA_REGION", "europe-west2")
RAG_REGION = os.environ.get("WRENFIELD_RAG_REGION", "us-central1")
MODEL = os.environ.get("WRENFIELD_CLOUD_MODEL", "gemini-3.8-flash")
JUDGE_MODEL = os.environ.get("WRENFIELD_CLOUD_JUDGE_MODEL", "gemini-3.8-flash")


def use_vertex() -> None:
    """Point google-genai at Vertex AI (global endpoint) for this process. Call before importing ADK agents.

    A Gemini API key in the environment would win over Vertex AI if it stayed, so it is removed here.
    """
    if not PROJECT:
        raise SystemExit("Set GOOGLE_CLOUD_PROJECT to your project id first.")
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "TRUE"
    os.environ["GOOGLE_CLOUD_LOCATION"] = MODEL_LOCATION
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        os.environ.pop(k, None)


def model(name: str | None = None):
    """A Gemini model on Vertex AI at the global endpoint, whatever region the agent itself runs in.

    An agent deployed to europe-west1 inherits GOOGLE_CLOUD_LOCATION=europe-west1, and every model call would be a
    404; giving the model its own client location fixes it (spike 2, chapter 23).
    """
    from google.adk.models import Gemini
    return Gemini(model=name or MODEL, client_kwargs={"enterprise": True, "location": MODEL_LOCATION})


def credentials():
    """User or service-account credentials with a quota project. DLP and the telemetry API refuse user credentials
    without one (403 "requires a quota project"; chapters 25 and 26)."""
    import google.auth
    creds, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
    if hasattr(creds, "with_quota_project"):
        creds = creds.with_quota_project(PROJECT)
    return creds


def http():
    """An authorised requests session for REST calls with no client library (DLP, Cloud Trace)."""
    from google.auth.transport.requests import AuthorizedSession
    return AuthorizedSession(credentials())


def client(location: str | None = None):
    """The Vertex AI client for Agent Runtime, Sessions and Memory Bank.

    google-cloud-aiplatform 2.13.0 warns that vertexai.Client is deprecated in favour of agentplatform.Client, whose
    API is different (runtimes, sessions and memory_banks instead of agent_engines). The labs use the form that
    worked end to end in December 2026 and silence that one warning; chapter 28's upgrade steps apply when you move.
    """
    import warnings

    import vertexai
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="The vertexai.Client class is deprecated", category=FutureWarning)
        return vertexai.Client(project=PROJECT, location=location or AGENT_REGION)

