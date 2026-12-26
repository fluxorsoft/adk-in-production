"""Chapter 9: memory across calls. Each step runs in its own process, like separate phone calls.

  python labs/ch09/memory.py <sqlite|pg> <first|again|other> [old]

  sqlite = ADK's SqliteMemoryService (keyword search over the stored conversation)
  pg     = wrenfield.memory_pg.PgVectorMemoryService (search by meaning; repair facts only)
  old    = spike 2's first instruction, without the two rules (query never empty; never claim a memory you lack)
"""
import asyncio
import sys

from google.adk import Agent, Runner
from google.adk.memory import SqliteMemoryService
from google.adk.sessions import InMemorySessionService
from google.adk.tools.load_memory_tool import load_memory

from wrenfield import settings
from wrenfield.memory_pg import PgVectorMemoryService
from wrenfield.runner import text, turn, usage_line
from wrenfield.tools import REFERRALS, refer_to_surveyor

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


async def main():
    backend, step = sys.argv[1], sys.argv[2]
    old = len(sys.argv) > 3 and sys.argv[3] == "old"
    mem = SqliteMemoryService(str(settings.WORK / "memory.db")) if backend == "sqlite" else PgVectorMemoryService()
    agent = Agent(name="repairs_line", model=settings.model_chain(), instruction=OLD if old else NEW,
                  tools=[load_memory, refer_to_surveyor])
    svc = InMemorySessionService()
    runner = Runner(agent=agent, app_name=APP, session_service=svc, memory_service=mem)
    user, words = STEPS[step]
    s = await svc.create_session(app_name=APP, user_id=user)
    print(f"  [{backend}, {step}, {'old' if old else 'new'} instruction] {user}: {words}")
    await turn(runner, user, s.id, text(words))
    await mem.add_session_to_memory(await svc.get_session(app_name=APP, user_id=user, session_id=s.id))
    print(f"  referred to a surveyor: {REFERRALS or 'no'}")
    print("  " + usage_line())
    if backend == "sqlite":
        await mem.close()


asyncio.run(main())
