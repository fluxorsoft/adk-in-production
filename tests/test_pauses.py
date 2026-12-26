"""Finding pauses that wait for a person (chapter 12). A client that reads only snake_case finds nothing in camelCase
JSON, and the surveyor sees "nothing to sign" while a hazard job waits."""
from google.adk.events import Event
from google.genai import types

from wrenfield.runner import pending_pauses


def _call(cid, name="adk_request_input"):
    return {"function_call": {"id": cid, "name": name, "args": {}}}


def test_snake_case_json():
    events = [{"timestamp": 1.0, "content": {"parts": [_call("a")]}},
              {"timestamp": 2.0, "content": {"parts": [_call("b")]}},
              {"timestamp": 3.0, "content": {"parts": [{"function_response": {"id": "a", "response": {}}}]}}]
    assert [fc["id"] for fc, _ in pending_pauses(events)] == ["b"]


def test_camel_case_json():
    events = [{"timestamp": 1.0, "content": {"parts": [{"functionCall": {"id": "x", "name": "adk_request_input"}}]}},
              {"timestamp": 2.0, "content": {"parts": [{"functionResponse": {"id": "y", "response": {}}}]}}]
    found = pending_pauses(events)
    assert len(found) == 1 and found[0][0]["id"] == "x" and found[0][1] == 1.0


def test_adk_event_objects():
    ask = Event(author="wf", content=types.Content(role="model", parts=[types.Part(
        function_call=types.FunctionCall(id="c1", name="adk_request_confirmation", args={}))]))
    other = Event(author="wf", content=types.Content(role="model", parts=[types.Part(
        function_call=types.FunctionCall(id="c2", name="raise_repair", args={}))]))
    assert [fc.id for fc, _ in pending_pauses([ask, other])] == ["c1"]


def test_only_the_named_kinds():
    events = [{"content": {"parts": [_call("a", "adk_request_confirmation")]}}]
    assert pending_pauses(events, names=("adk_request_input",)) == []
