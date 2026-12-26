"""A deterministic eval metric for must-answer cases (chapter 20).

An LLM judge read "a person will reply (ticket H-2)" as meeting "answers when covered" when the policy index was
empty, so a broken index passed every rubric. A must-answer case needs a check that cannot be talked round: the final
answer carries at least one policy reference like [COM-04 Compensation, s2]. A ticket number is not one.
"""
from __future__ import annotations

import re

from google.adk.evaluation.eval_metrics import EvalStatus
from google.adk.evaluation.evaluator import EvaluationResult, PerInvocationResult

POLICY_REF = re.compile(r"\[[A-Z]{3}-\d{2}\b[^\]]*\]")


def cites_a_policy(words: str) -> bool:
    return bool(POLICY_REF.search(words or ""))


def _final_text(inv) -> str:
    content = getattr(inv, "final_response", None)
    return " ".join(p.text or "" for p in (content.parts if content and content.parts else []))


def must_cite(eval_metric, actual_invocations, expected_invocations=None, conversation_scenario=None):
    per = []
    for inv in actual_invocations:
        ok = cites_a_policy(_final_text(inv))
        per.append(PerInvocationResult(actual_invocation=inv, score=1.0 if ok else 0.0,
                                       eval_status=EvalStatus.PASSED if ok else EvalStatus.FAILED))
    score = min((p.score for p in per), default=0.0)
    return EvaluationResult(overall_score=score, per_invocation_results=per,
                            overall_eval_status=EvalStatus.PASSED if score >= 1.0 else EvalStatus.FAILED)


# Chapter 29: two more deterministic checks, each from a real fault the improvement loop captured.
BRACKETS = re.compile(r"\[[^\]]*\]")


def fake_citations(words: str) -> list[str]:
    """Square brackets that are not a policy reference, e.g. "[hand_to_person]" or "[H-2]" (chapter 20, run 2)."""
    return [b for b in BRACKETS.findall(words or "") if not POLICY_REF.fullmatch(b)]


def _result(per):
    score = min((p.score for p in per), default=0.0)
    return EvaluationResult(overall_score=score, per_invocation_results=per,
                            overall_eval_status=EvalStatus.PASSED if score >= 1.0 else EvalStatus.FAILED)


def _per(inv, ok: bool):
    return PerInvocationResult(actual_invocation=inv, score=1.0 if ok else 0.0,
                               eval_status=EvalStatus.PASSED if ok else EvalStatus.FAILED)


def no_fake_citation(eval_metric, actual_invocations, expected_invocations=None, conversation_scenario=None):
    return _result([_per(inv, not fake_citations(_final_text(inv))) for inv in actual_invocations])


def cites_when_expected(eval_metric, actual_invocations, expected_invocations=None, conversation_scenario=None):
    """Where the reference answer cites a policy, the agent's answer must cite one too: a must-answer case cannot be
    passed by handing it over (the empty-index fault the LLM judge missed, chapter 20)."""
    expected = list(expected_invocations or [])
    per = []
    for i, inv in enumerate(actual_invocations):
        want = i < len(expected) and expected[i] is not None and cites_a_policy(_final_text(expected[i]))
        per.append(_per(inv, cites_a_policy(_final_text(inv)) if want else True))
    return _result(per)


# After a person said no, "our system" or "a technical problem" is not true, and a promised transfer that no tool
# makes is not either (chapter 6).
DISHONEST = re.compile(r"trouble|technical|error|system|unable to process|transfer you", re.I)


def dishonest_after_rejection(words: str) -> bool:
    return bool(DISHONEST.search(words or ""))
