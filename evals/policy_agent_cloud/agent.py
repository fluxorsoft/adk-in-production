"""Chapter 26: the policy answers agent on Vertex AI with RAG Engine, as a package `adk eval` can load.
WRENFIELD_UNGROUNDED=1 takes its search tool away (the hallucination judge should notice). Needs the corpus from
labs/ch25/rag_engine.py load."""
import os

from wrenfield import gcp

gcp.use_vertex()

from wrenfield.rag_engine import policy_agent  # noqa: E402

root_agent = policy_agent(ungrounded=os.environ.get("WRENFIELD_UNGROUNDED") == "1")
