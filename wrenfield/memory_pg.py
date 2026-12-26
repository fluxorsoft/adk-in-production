"""A small memory service on PostgreSQL + pgvector: search by meaning, the same idea as Memory Bank (chapter 9).

ADK 2.17.1 has no PostgreSQL memory service (it has in-memory, SQLite keyword search, and the Vertex AI services),
so this one implements ADK's BaseMemoryService. Two rules from the spikes are built in:

* Keep repair history, never the conversation. A session is turned into RepairFacts (problem, room, whether it came
  back); nothing else is stored, so a family member, a health detail or a card number cannot end up in memory.
  This is data minimisation by construction (UK GDPR), not by hoping the model leaves things out.
* An empty query is an error, as it is on Memory Bank (a 400). SQLite memory quietly returns nothing for an empty
  query, which hides the agent's bug on the open path and breaks it on Google Cloud (spike 2).
"""
from __future__ import annotations

import asyncio
import re
import uuid
from datetime import datetime, timezone
from typing import Callable, Literal

from google.adk.memory import BaseMemoryService
from google.adk.memory.base_memory_service import SearchMemoryResponse
from google.adk.memory.memory_entry import MemoryEntry
from google.genai import types
from pydantic import BaseModel, Field

from . import settings

PEOPLE = re.compile(r"\b(my |the |our |his |her |their )?(son|daughter|baby|child|children|kids?|husband|wife|partner|"
                    r"mum|mother|dad|father|nan|gran|grandad|grandson|granddaughter|brother|sister|lodger)('s|s')?\s*",
                    re.I)


class RepairFact(BaseModel):
    """What the landlord needs to remember about a repair, and nothing more."""
    problem: str = Field(description="the defect in a few words, e.g. 'black mould on the outside wall'")
    room: Literal["bedroom", "bathroom", "kitchen", "living room", "hall", "whole home", "outside", "other"]
    came_back: bool = Field(description="true if the caller says it happened before or has come back")


class RepairFacts(BaseModel):
    facts: list[RepairFact]


def clean(words: str) -> str:
    """Remove mentions of people from a memory line: 'my son's bedroom' -> 'bedroom'."""
    return re.sub(r"\s{2,}", " ", PEOPLE.sub("", words)).strip()


def fact_text(f: RepairFact) -> str:
    line = f"Reported {clean(f.problem)} in the {f.room}" + (" (it had come back)" if f.came_back else "")
    return line + "."


def check_query(query: str) -> str:
    if not query or not query.strip():
        raise ValueError("memory search query is empty: name the problem in a few words, e.g. 'black mould bedroom'")
    return query.strip()


def extract_facts_with_model(transcript: str) -> list[RepairFact]:
    """Ask a model for the repair facts only. The schema has no field for anything else."""
    from google import genai
    r = genai.Client().models.generate_content(
        model=settings.MODEL,
        contents=("From this repairs-line call, list each repair the caller reported. Keep only the problem, the "
                  "room and whether it came back. Never include people, family, health, money or contact details."
                  f"\n\nCall:\n{transcript}"),
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=RepairFacts))
    return RepairFacts.model_validate_json(r.text).facts


class PgVectorMemoryService(BaseMemoryService):
    def __init__(self, dsn: str = settings.PG_DSN, table: str = "tenant_memories", max_results: int = 3,
                 max_distance: float = 0.5,
                 extract: Callable[[str], list[RepairFact]] = extract_facts_with_model,
                 embed: Callable[[str, str], list[float]] | None = None):
        self.dsn, self.table, self.max_results, self.max_distance = dsn, table, max_results, max_distance
        self.extract = extract
        if embed is None:
            from .rag import embed_one as embed
        self.embed = embed
        self._ready = False

    def _conn(self):
        import psycopg
        c = psycopg.connect(self.dsn, autocommit=True)
        if not self._ready:
            c.execute("CREATE EXTENSION IF NOT EXISTS vector")
            c.execute(f"CREATE TABLE IF NOT EXISTS {self.table} (id text primary key, app_name text, user_id text, "
                      f"body text, created_at timestamptz, emb vector({settings.EMBED_DIM}))")
            self._ready = True
        return c

    def _store(self, app_name: str, user_id: str, lines: list[str]) -> int:
        with self._conn() as c:
            for line in lines:
                v = self.embed(line, "RETRIEVAL_DOCUMENT")
                c.execute(f"INSERT INTO {self.table} VALUES (%s, %s, %s, %s, %s, %s::vector)",
                          (str(uuid.uuid4()), app_name, user_id, line, datetime.now(timezone.utc), str(v)))
        return len(lines)

    async def add_session_to_memory(self, session) -> None:
        said = []
        for ev in session.events:
            if ev.author == "user" and ev.content and ev.content.parts:
                said += [p.text for p in ev.content.parts if p.text]
        if not said:
            return
        facts = await asyncio.to_thread(self.extract, "\n".join(said))
        await asyncio.to_thread(self._store, session.app_name, session.user_id, [fact_text(f) for f in facts])

    async def add_memory(self, *, app_name, user_id, memories, custom_metadata=None) -> None:
        lines = [clean(" ".join(p.text or "" for p in m.content.parts)) for m in memories]
        await asyncio.to_thread(self._store, app_name, user_id, [x for x in lines if x])

    def _search(self, app_name: str, user_id: str, query: str) -> list[tuple[str, str, datetime, float]]:
        v = self.embed(query, "RETRIEVAL_QUERY")
        with self._conn() as c:
            return c.execute(
                f"SELECT id, body, created_at, emb <=> %s::vector AS d FROM {self.table} "
                "WHERE app_name = %s AND user_id = %s ORDER BY d LIMIT %s",
                (str(v), app_name, user_id, self.max_results)).fetchall()

    async def search_memory(self, *, app_name, user_id, query) -> SearchMemoryResponse:
        q = check_query(query)
        rows = await asyncio.to_thread(self._search, app_name, user_id, q)
        return SearchMemoryResponse(memories=[
            MemoryEntry(id=i, content=types.Content(role="user", parts=[types.Part(text=body)]), author="memory",
                        timestamp=ts.isoformat(), custom_metadata={"distance": round(d, 3)})
            for i, body, ts, d in rows if d <= self.max_distance])

    def dump(self, app_name: str) -> list[dict]:
        """Everything stored for an app, for the lab's printout (who, what)."""
        with self._conn() as c:
            rows = c.execute(f"SELECT user_id, body FROM {self.table} WHERE app_name = %s ORDER BY created_at",
                             (app_name,)).fetchall()
        return [{"user_id": u, "memory": b} for u, b in rows]


