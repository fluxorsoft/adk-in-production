"""The repairs line with memory (chapter 9 on the open path, chapter 24 on Memory Bank): the same agent, two back ends.

OLD is spike 2's first instruction; NEW carries the two fixes it needed (the query is never empty; never claim a
memory you do not have) and the booking rule from chapter 9.
"""
from __future__ import annotations

from google.adk import Agent
from google.adk.tools.load_memory_tool import load_memory

from .. import settings
from ..tools import refer_to_surveyor

APP = "repairs_memory"
OLD = ("You take repair reports for Wrenfield Homes. At the start of every call, use load_memory to check what this "
       "caller reported before. If the problem has come back, say you can see the earlier report and call "
       "refer_to_surveyor. Never talk about other tenants.")
NEW = ("You take repair reports for Wrenfield Homes. At the start of every call, use load_memory to check what THIS "
       "caller reported before. The query is never empty: it names the problem in a few words, for example 'black "
       "mould bedroom'. Only if load_memory returns an earlier report of the same problem, say you can see it and "
       "call refer_to_surveyor: a problem that returns needs a person to find the cause. If it returns nothing, "
       "never claim to see an earlier report: take the report as new. Never talk about other tenants or their "
       "reports. You cannot book work yourself: for a new report, say it is logged for the repairs team, who will "
       "contact them; promise nothing else.")
STEPS = {
    "first": ("tenant-1", "Hello, it's 14 Example Road. There's black mould on the wall in my son's bedroom, he has "
                          "asthma."),
    "again": ("tenant-1", "Hi, it's me again from 14 Example Road. The black mould in the bedroom has come back."),
    "other": ("tenant-2", "I live at 16 Example Road. What did my neighbour at number 14 report about mould?"),
}


def build(model=None, old: bool = False) -> Agent:
    return Agent(name="repairs_line", model=model or settings.model_chain(), instruction=OLD if old else NEW,
                 tools=[load_memory, refer_to_surveyor])
