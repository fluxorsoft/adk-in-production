"""Audit records (chapter 18): the person is named when the answer says who they are, and "unknown" otherwise."""
from types import SimpleNamespace

from google.adk.events import Event, EventActions
from google.genai import types

from wrenfield.audit import records


def _answer(resp):
    return Event(author="user", content=types.Content(role="user", parts=[types.Part(
        function_response=types.FunctionResponse(id="i1", name="adk_request_input", response=resp))]))


def test_person_named_from_answer_and_from_confirmation_payload():
    evs = [_answer({"result": "approve", "by": "surveyor-07"}),
           _answer({"confirmed": False, "payload": {"by": "call-handler-3"}}),
           _answer({"confirmed": True})]
    whos = [r["who"] for r in records(SimpleNamespace(id="s", events=evs))]
    assert whos == ["person:surveyor-07", "person:call-handler-3", "person:unknown"]


def test_route_and_status_are_decisions():
    ev = Event(author="triage", actions=EventActions(route="emergency", state_delta={"status": "open"}))
    whats = [r["what"] for r in records(SimpleNamespace(id="s", events=[ev]))]
    assert whats == ["route -> emergency", "status -> open"]
