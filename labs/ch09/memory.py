"""Chapter 9: memory across calls. Each step runs in its own process, like separate phone calls.

  python labs/ch09/memory.py <sqlite|pg> <first|again|other> [old]

  sqlite = ADK's SqliteMemoryService (keyword search over the stored conversation)
  pg     = wrenfield.memory_pg.PgVectorMemoryService (search by meaning; repair facts only)
  old    = spike 2's first instruction, without the two rules (query never empty; never claim a memory you lack)
"""
import asyncio
import sys

from google.adk import Runner
from google.adk.memory import SqliteMemoryService
from google.adk.sessions import InMemorySessionService

from wrenfield import settings
from wrenfield.agents import memory_line
from wrenfield.memory_pg import PgVectorMemoryService
from wrenfield.runner import text, turn, usage_line
from wrenfield.tools import REFERRALS

APP, OLD, NEW, STEPS = memory_line.APP, memory_line.OLD, memory_line.NEW, memory_line.STEPS


async def main():
    backend, step = sys.argv[1], sys.argv[2]
    old = len(sys.argv) > 3 and sys.argv[3] == "old"
    mem = SqliteMemoryService(str(settings.WORK / "memory.db")) if backend == "sqlite" else PgVectorMemoryService()
    agent = memory_line.build(old=old)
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
