"""Policy answers with citations from pgvector (chapter 15); `adk eval` loads it through evals/policy_agent."""
from __future__ import annotations

import os
from pathlib import Path

from google.adk import Agent

from .. import settings
from ..rag import search_policy
from ..tools import hand_to_person

# The instruction lives in a text file: the chapter 29 improvement loop may propose changes to it (and to rubric
# text), never to code, tests, eval cases or thresholds. WRENFIELD_POLICY_INSTRUCTION points at a candidate file
# while the loop's gate runs.
INSTRUCTION_FILE = Path(__file__).resolve().parents[1] / "instructions" / "policy_answers.txt"


def instruction() -> str:
    path = Path(os.environ.get("WRENFIELD_POLICY_INSTRUCTION") or INSTRUCTION_FILE)
    return path.read_text(encoding="utf-8").strip()


INSTRUCTION = instruction()


def build(model=None) -> Agent:
    return Agent(name="policy_answers", model=model or settings.model_chain(), instruction=instruction(),
                 tools=[search_policy, hand_to_person],
                 generate_content_config=None if model else settings.chain_config())
