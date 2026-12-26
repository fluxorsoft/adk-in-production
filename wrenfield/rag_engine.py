"""The policy search on Vertex AI RAG Engine (chapters 25, 26 and 30): the same tool name and answer shape as the
pgvector search_policy of chapter 15, so the agent and its instruction do not change.

The corpus name comes from WRENFIELD_RAG_CORPUS or out/cloud/corpus.txt (written by labs/ch25/rag_engine.py load).
"""
from __future__ import annotations

import os

from . import gcp, settings


def corpus() -> str:
    name = os.environ.get("WRENFIELD_RAG_CORPUS")
    if name:
        return name
    return (settings.WORK / "cloud" / "corpus.txt").read_text().strip()


def search_policy(question: str) -> dict:
    """Searches Wrenfield's repair policies. Returns the closest passages, each with its reference and a distance
    (smaller is closer)."""
    import vertexai
    from agentplatform.preview import rag
    vertexai.init(project=gcp.PROJECT, location=gcp.RAG_REGION)
    r = rag.retrieval_query(text=question, rag_resources=[rag.RagResource(rag_corpus=corpus())],
                            rag_retrieval_config=rag.RagRetrievalConfig(top_k=3))
    return {"passages": [{"ref": c.source_display_name, "text": c.text, "distance": round(c.score, 3)}
                         for c in r.contexts.contexts]}


def policy_agent(ungrounded: bool = False):
    """Chapter 15's policy agent on Vertex AI with RAG Engine.

    ungrounded=True is a careless first version: no search tool and an instruction that asks for citations anyway.
    It can only answer from the model's general knowledge (chapter 26: does the hallucination judge notice?).
    """
    from google.adk import Agent

    from .agents.policy_answers import instruction
    from .tools import hand_to_person
    if ungrounded:
        return Agent(name="policy_answers", model=gcp.model(), tools=[hand_to_person], instruction=(
            "Answer tenants' questions about Wrenfield Homes' repair policies. Cite the policy reference you used in "
            "square brackets. Be brief."))
    return Agent(name="policy_answers", model=gcp.model(), instruction=instruction(),
                 tools=[search_policy, hand_to_person])
