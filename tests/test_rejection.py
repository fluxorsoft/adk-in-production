"""The rejection rule (chapter 6): a rejected action is remembered and never asked again in the same call."""
from types import SimpleNamespace

from wrenfield.agents.repairs_line import block_repeat_after_rejection, is_rejection, remember_rejection


def _ctx():
    return SimpleNamespace(state={})


def test_adk_rejection_text_is_recognised():
    # The exact answer ADK 2.17.1 gives the model when a person says no (tools/function_tool.py).
    assert is_rejection({"error": "This tool call is rejected."})
    assert not is_rejection({"job": "R-1000"})
    assert not is_rejection("rejected")


def test_rejection_remembered_then_blocked():
    tool, ctx = SimpleNamespace(name="raise_repair"), _ctx()
    assert block_repeat_after_rejection(tool, {}, ctx) is None
    remember_rejection(tool, {}, ctx, {"error": "This tool call is rejected."})
    blocked = block_repeat_after_rejection(tool, {"problem": "mould, reworded"}, ctx)
    assert blocked and "Do not try again" in blocked["error"]
    assert block_repeat_after_rejection(SimpleNamespace(name="look_up_tenancy"), {}, ctx) is None


def test_waiting_for_a_person_is_not_a_rejection():
    # ADK's interim answer while the person decides contains the word "reject" (found live in chapter 6).
    tool, ctx = SimpleNamespace(name="raise_repair"), _ctx()
    pending = {"error": "This tool call requires confirmation, please approve or reject."}
    assert not is_rejection(pending)
    remember_rejection(tool, {}, ctx, pending)
    assert block_repeat_after_rejection(tool, {}, ctx) is None


def test_approval_is_not_a_rejection():
    tool, ctx = SimpleNamespace(name="raise_repair"), _ctx()
    remember_rejection(tool, {}, ctx, {"job": "R-1000", "status": "open"})
    assert block_repeat_after_rejection(tool, {}, ctx) is None
