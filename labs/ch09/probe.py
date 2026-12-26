"""Chapter 9: what each memory service does with an empty query, and what it keeps."""
import asyncio
import sqlite3

from google.adk.memory import SqliteMemoryService

from wrenfield import settings
from wrenfield.memory_pg import PgVectorMemoryService


async def main():
    sq = SqliteMemoryService(str(settings.WORK / "memory.db"))
    r = await sq.search_memory(app_name="repairs_memory", user_id="tenant-1", query="")
    print(f"  SqliteMemoryService, empty query: {len(r.memories)} memories, no error (the agent's bug stays hidden)")
    await sq.close()
    try:
        await PgVectorMemoryService().search_memory(app_name="repairs_memory", user_id="tenant-1", query="")
    except ValueError as e:
        print(f"  PgVectorMemoryService, empty query: ValueError: {e}")
    print("\n  what SQLite memory keeps (every event's text, word for word):")
    with sqlite3.connect(settings.WORK / "memory.db") as c:
        for user, author, body in c.execute("SELECT user_id, author, search_text FROM memory_events "
                                            "WHERE app_name = 'repairs_memory' ORDER BY id"):
            print(f"    {user} {author:12s} {body[:150]}")
    print("\n  what the pgvector memory keeps (repair facts only):")
    for row in PgVectorMemoryService().dump("repairs_memory"):
        print(f"    {row['user_id']} {row['memory']}")


asyncio.run(main())
