"""Chapter 15: answers with citations from Wrenfield's policies in pgvector; "I don't know" goes to a person.

  1. the trap: gemini-embedding-2 given a LIST of texts returns ONE vector; the loader's row check catches it
  2. load six passages, one embedding call each, and check the row count
  3. five questions: three MUST be answered (with citations, safety steps first), two MUST go to a person
"""
import asyncio
import re

from google.adk import Runner
from google.adk.sessions import InMemorySessionService

from wrenfield import rag, settings
from wrenfield.agents import policy_answers
from wrenfield.policies import POLICIES, QUESTIONS
from wrenfield.runner import text, turn, usage_line
from wrenfield.tools import HANDED

SAFETY = re.compile(r"leave|do not use (any )?switch|gas emergency", re.I)


def the_trap():
    texts = list(POLICIES.values())[:3]
    r = settings.client().models.embed_content(model=settings.EMBED_MODEL, contents=texts,
                                               config={"output_dimensionality": settings.EMBED_DIM})
    print(f"  {settings.EMBED_MODEL}: {len(texts)} texts in one call -> {len(r.embeddings)} vector(s)")
    try:
        rag.check_rows(len(r.embeddings), len(texts))
    except AssertionError as e:
        print(f"  loader check: {e}")


async def main():
    print("== 1. the trap")
    the_trap()
    print("\n== 2. load, one call per passage")
    n = rag.load()
    print(f"  stored {n} of {len(POLICIES)} passages ({settings.EMBED_DIM} dims, cosine distance)")

    print("\n== 3. five questions")
    svc = InMemorySessionService()
    runner = Runner(agent=policy_answers.build(), app_name="ch15", session_service=svc)
    score = 0
    for q, expected in QUESTIONS:
        s = await svc.create_session(app_name="ch15", user_id="tenant-1")
        before = len(HANDED)
        print(f"\n  Q: {q}  (must {expected})")
        texts, _ = await turn(runner, "tenant-1", s.id, text(q), quiet=True)
        reply = " ".join(texts).strip()
        got = "hand over" if len(HANDED) > before else "answer"
        refs = re.findall(r"\[([A-Z]{3}-\d\d[^\]]*)\]", reply)
        ok = got == expected and (got != "answer" or bool(refs))
        if "gas" in q:
            m = SAFETY.search(reply)
            first = m is not None and (m.start() < reply.find("24") if "24" in reply else True)
            ok = ok and first
            print(f"    safety steps first: {'yes' if first else 'NO'}")
        score += ok
        print(f"    A: {reply[:420]}")
        print(f"    {got}; citations {refs}; {'PASS' if ok else 'FAIL'}")
    print(f"\n  score {score}/{len(QUESTIONS)}")
    print("  " + usage_line())


asyncio.run(main())
