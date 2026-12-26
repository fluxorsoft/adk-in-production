"""The triage graph (chapters 10 to 12): classify a report, route it, raise the right job with its legal deadline in
state, and pause for a surveyor before any hazard job is closed.

    START -> intake -> classify -> route -> make_safe | damp_job | book_slot
    make_safe, damp_job -> surveyor_signoff (RequestInput) -> signoff_decision -> close | reopen | escalate

ADK has no time-out for a pending RequestInput: if nobody answers, the workflow waits for ever. The repairs line's
sweeper (wrenfield.sweeper) answers "timeout" to a pause older than a limit, and the graph turns that into the safe
default: escalate to the duty manager, the job stays OPEN. Never close on silence.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from google.adk import Agent, Event, Workflow
from google.adk.events import RequestInput
from google.adk.workflow import RetryConfig, node
from pydantic import BaseModel

from .. import settings
from ..deadlines import deadlines_for

APP = "triage"


class Triage(BaseModel):
    category: Literal["emergency", "damp_and_mould", "routine"]
    reason: str


def intake(node_input: str):
    now = datetime.now(timezone.utc)
    yield Event(state={"report": node_input, "aware_at": now.isoformat(timespec="seconds"), "status": "open"})


def build_classify(model=None):
    agent = Agent(
        name="classify", model=model or settings.model_chain(), output_schema=Triage, output_key="triage",
        instruction=("Classify this repair report for a social landlord. emergency = an imminent risk to health or "
                     "safety (gas smell, exposed live wires, no heating or water for a vulnerable household, a major "
                     "leak, water coming through a light fitting). damp_and_mould = damp or mould. routine = "
                     "everything else. Report: {report}"))
    # The free tier answers 503 "high demand" at busy times (spike 1): retry the model step, then fail visibly.
    return node(agent, retry_config=RetryConfig(max_attempts=3, initial_delay=2.0))


def route(triage: Any, aware_at: str):
    t = triage if isinstance(triage, Triage) else Triage.model_validate(triage)
    due = deadlines_for(t.category, datetime.fromisoformat(aware_at))
    yield Event(route=t.category, state={"category": t.category, "reason": t.reason, **due})


def make_safe(make_safe_by: str):
    yield Event(state={"job": "make-safe"}, message=f"Emergency job raised: make safe by {make_safe_by} (24 hours).")


def damp_job(investigate_by: str):
    yield Event(state={"job": "damp-and-mould"},
                message=f"Damp and mould job raised: surveyor to investigate by {investigate_by} (10 working days).")


def book_slot():
    yield Event(state={"job": "routine", "status": "booked"},
                message="Routine job: an appointment within 20 working days was offered.")


def surveyor_signoff(report: str, category: str, job: str):
    yield RequestInput(message=(f"SURVEYOR SIGN-OFF needed before this hazard job is closed.\nReport: {report}\n"
                                f"Category: {category}  Job: {job}\nAnswer: approve | reject"))


def decision_of(node_input: Any) -> tuple[str, str]:
    """(decision, who) from the person's answer: a string, or a dict with result/decision and by."""
    if isinstance(node_input, dict):
        choice = str(node_input.get("result") or node_input.get("decision") or "").strip().lower()
        who = str(node_input.get("by") or "unknown")
    else:
        choice, who = str(node_input).strip().lower(), "unknown"
    return (choice if choice in ("approve", "reject") else "timeout"), who


def signoff_decision(node_input: Any):
    choice, who = decision_of(node_input)
    yield Event(route=choice, state={"surveyor_answer": choice, "answered_by": who,
                                     "answered_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})


def close_job(answered_by: str):
    yield Event(state={"status": "closed"}, message=f"Job closed after sign-off by {answered_by}.")


def reopen_job(answered_by: str):
    yield Event(state={"status": "reopened"}, message=f"Sign-off rejected by {answered_by}: job reopened.")


def escalate():
    # The safe default: nobody answered in time, so a person with authority is told. The job stays open.
    yield Event(state={"status": "open, escalated to duty manager"},
                message="No surveyor answered in time: escalated to the duty manager. The job stays OPEN.")


def build(model=None) -> Workflow:
    classify = build_classify(model)
    return Workflow(name=APP, edges=[
        ("START", intake, classify, route),
        (route, {"emergency": make_safe, "damp_and_mould": damp_job, "routine": book_slot}),
        (make_safe, surveyor_signoff),
        (damp_job, surveyor_signoff),
        (surveyor_signoff, signoff_decision),
        (signoff_decision, {"approve": close_job, "reject": reopen_job, "timeout": escalate}),
    ])
