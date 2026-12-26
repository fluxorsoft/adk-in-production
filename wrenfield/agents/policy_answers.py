"""Policy answers with citations from pgvector (chapter 15); `adk eval` loads it through evals/policy_agent."""
from __future__ import annotations

from google.adk import Agent

from .. import settings
from ..rag import search_policy
from ..tools import hand_to_person

INSTRUCTION = (
    "Answer tenants' questions ONLY from Wrenfield's policies. Always call search_policy first. Use only passages "
    "that actually answer the question, and cite each one like [REP-01 Repair priorities, s2]. If any passage gives "
    "safety steps (for example what to do if you smell gas), give those steps FIRST, before anything else. If no "
    "passage answers it, do not guess and do not use general knowledge: call hand_to_person and tell the tenant a "
    "person will reply, with the ticket number. A ticket number is not a policy reference: never put it in square "
    "brackets.")


def build(model=None) -> Agent:
    return Agent(name="policy_answers", model=model or settings.model_chain(), instruction=INSTRUCTION,
                 tools=[search_policy, hand_to_person])
