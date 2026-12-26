"""The repairs line agent: look up the tenancy, then raise one repair. raise_repair asks a person first.

Chapter 5 builds it; chapter 6 adds the rejection rule. Spike 1: after a person said no, the model called
raise_repair again at once with new wording, which asked the person again. Pestering a person until they say yes
is how rubber-stamping starts. Three parts to the fix: the instruction (a request), two callbacks (a rule), and
honest words to the caller.
"""
from __future__ import annotations

from google.adk import Agent
from google.adk.tools.function_tool import FunctionTool

from .. import settings
from ..tools import look_up_tenancy, raise_repair

INSTRUCTION = (
    "You take repair reports for Wrenfield Homes, a housing association. Look up the tenancy first, then raise one "
    "repair with the right priority. emergency = danger to health or safety now (a gas smell, exposed live wiring, "
    "no heating for a vulnerable household, a major leak). damp_and_mould = any damp or mould. Otherwise routine. "
    "Tell the caller the job reference.")
REJECTION_RULE = (
    " If a member of staff rejects an action, do not try it again in any form. Tell the caller plainly that the "
    "job was not raised on this call and that a member of staff will call them back today. Do not say there was "
    "a technical problem: a person made a decision.")


def is_rejection(tool_response) -> bool:
    """ADK's answer when a person says no to a confirmation is an error that mentions the rejection."""
    return isinstance(tool_response, dict) and "reject" in str(tool_response.get("error", "")).lower()


def remember_rejection(tool, args, tool_context, tool_response):
    """after_tool: remember a rejected action for the rest of this session."""
    if is_rejection(tool_response):
        tool_context.state[f"rejected:{tool.name}"] = True
    return None


def block_repeat_after_rejection(tool, args, tool_context):
    """before_tool: a rejected action is never asked again in the same session. No pestering a person into a yes."""
    if tool_context.state.get(f"rejected:{tool.name}"):
        print(f"    rule: {tool.name} was rejected earlier in this call; blocked, the person is not asked again")
        return {"error": "A member of staff rejected this action. Do not try again. Tell the caller the job was not "
                         "raised and a member of staff will call them back today."}
    return None


def build(model=None, confirm: bool = True, with_rule: bool = True, name: str = "repairs_line") -> Agent:
    """confirm=False is chapter 5's first agent; chapter 6 adds the confirmation, then the rejection rule."""
    kw = dict(before_tool_callback=block_repeat_after_rejection, after_tool_callback=remember_rejection) \
        if (confirm and with_rule) else {}
    raise_tool = FunctionTool(func=raise_repair, require_confirmation=True) if confirm else raise_repair
    return Agent(name=name, model=model or settings.model_chain(),
                 instruction=INSTRUCTION + (REJECTION_RULE if (confirm and with_rule) else ""),
                 tools=[look_up_tenancy, raise_tool], **kw)
