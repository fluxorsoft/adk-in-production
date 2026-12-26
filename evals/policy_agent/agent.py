"""The chapter 15 policy answers agent, as a package `adk eval` can load. The policies must already be in pgvector
(bash labs/ch15/run.sh, or python -m wrenfield.rag)."""
from wrenfield.agents import policy_answers

root_agent = policy_answers.build()
