"""Policy answers with citations: Wrenfield's policies in PostgreSQL + pgvector (chapter 15).

gemini-embedding-2 returns ONE vector for a list of texts (it treats the list as one multimodal input), so every
text is embedded on its own, and the loader checks the row count after loading (spike 1: the index silently held
one chunk of six, and every answer went to a person, which looked like caution).
"""
from __future__ import annotations

from . import settings
from .policies import POLICIES


def _client():
    return settings.client()


def embed_one(text: str, task: str) -> list[float]:
    r = _client().models.embed_content(model=settings.EMBED_MODEL, contents=text,
                                       config={"output_dimensionality": settings.EMBED_DIM, "task_type": task})
    if len(r.embeddings) != 1:
        raise RuntimeError(f"expected one vector, got {len(r.embeddings)}")
    return list(r.embeddings[0].values)


def embed_each(texts: list[str], task: str) -> list[list[float]]:
    """One call per text: never trust a list call to return one vector per item."""
    return [embed_one(t, task) for t in texts]


def check_rows(stored: int, expected: int) -> None:
    """The loader's guard: fail loudly if the index holds fewer chunks than were given."""
    if stored != expected:
        raise AssertionError(f"only {stored} of {expected} chunks stored: check the embedding call")


def load(policies: dict[str, str] = POLICIES, table: str = "policy_chunks") -> int:
    import psycopg
    vecs = embed_each(list(policies.values()), "RETRIEVAL_DOCUMENT")
    check_rows(len(vecs), len(policies))
    with psycopg.connect(settings.PG_DSN, autocommit=True) as c:
        c.execute("CREATE EXTENSION IF NOT EXISTS vector")
        c.execute(f"DROP TABLE IF EXISTS {table}")
        c.execute(f"CREATE TABLE {table} (ref text primary key, body text, emb vector({settings.EMBED_DIM}))")
        for (ref, body), v in zip(policies.items(), vecs, strict=True):
            c.execute(f"INSERT INTO {table} VALUES (%s, %s, %s::vector)", (ref, body, str(v)))
        n = c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    check_rows(n, len(policies))
    return n


def search_policy(question: str) -> dict:
    """Searches Wrenfield's repair policies. Returns the closest passages, each with its reference and a distance
    (smaller is closer)."""
    import psycopg
    v = embed_one(question, "RETRIEVAL_QUERY")
    with psycopg.connect(settings.PG_DSN) as c:
        rows = c.execute("SELECT ref, body, emb <=> %s::vector AS d FROM policy_chunks ORDER BY d LIMIT 3",
                         (str(v),)).fetchall()
    return {"passages": [{"ref": r, "text": b, "distance": round(d, 3)} for r, b, d in rows]}


if __name__ == "__main__":
    print(f"  policies reloaded: {load()} passages")
