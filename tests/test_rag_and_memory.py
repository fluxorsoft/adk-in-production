"""RAG loader and memory rules from the spikes (chapters 9 and 15)."""
import asyncio

import pytest

from wrenfield import rag
from wrenfield.memory_pg import PgVectorMemoryService, RepairFact, check_query, clean, fact_text
from wrenfield.policies import POLICIES, QUESTIONS


def test_row_count_check_catches_one_vector_for_a_list():
    # gemini-embedding-2 returned one vector for six texts; zip() stored one chunk, silently (spike 1).
    with pytest.raises(AssertionError, match="only 1 of 6"):
        rag.check_rows(1, len(POLICIES))
    rag.check_rows(6, 6)


def test_embed_each_makes_one_call_per_text(monkeypatch):
    calls = []
    monkeypatch.setattr(rag, "embed_one", lambda t, task: calls.append(t) or [0.0])
    assert len(rag.embed_each(["a", "b", "c"], "RETRIEVAL_DOCUMENT")) == 3 and calls == ["a", "b", "c"]


def test_eval_questions_include_must_answer_cases():
    # Failing safe hid a broken index: every question went to a person and looked careful (spikes 1 and 2).
    kinds = [k for _, k in QUESTIONS]
    assert kinds.count("answer") >= 3 and kinds.count("hand over") >= 2


def test_memory_query_never_empty():
    # Memory Bank answers an empty query with a 400; SQLite memory returns nothing and hides the bug (spike 2).
    for q in ("", "   ", None):
        with pytest.raises(ValueError):
            check_query(q)
    assert check_query(" black mould bedroom ") == "black mould bedroom"


def test_memory_keeps_repair_history_not_people():
    assert clean("black mould in my son's bedroom") == "black mould in bedroom"
    line = fact_text(RepairFact(problem="black mould where the baby sleeps", room="bedroom", came_back=True))
    assert "baby" not in line and "bedroom" in line and "come back" in line
    assert set(RepairFact.model_fields) == {"problem", "room", "came_back"}   # no field for anything else


def test_pg_memory_rejects_empty_query_before_any_database_call():
    svc = PgVectorMemoryService(dsn="postgresql://nowhere/none", embed=lambda t, k: [0.0], extract=lambda s: [])
    with pytest.raises(ValueError):
        asyncio.run(svc.search_memory(app_name="a", user_id="u", query=""))


def test_must_cite_is_deterministic():
    from wrenfield.eval_metrics import cites_a_policy
    assert cites_a_policy("You may claim 20 pounds [COM-04 Compensation, s2].")
    assert not cites_a_policy("A member of the housing team will reply (ticket H-2).")
    assert not cites_a_policy("A person will reply [H-2].")
    assert not cites_a_policy("")


def test_fake_citations_are_brackets_that_are_not_policy_references():
    from wrenfield.eval_metrics import fake_citations
    assert fake_citations("Reply within one working day (Ticket H-1) [hand_to_person].") == ["[hand_to_person]"]
    assert fake_citations("See [COM-04 Compensation, s2]; ticket [H-2].") == ["[H-2]"]
    assert fake_citations("Leave the property [GAS-03 Gas safety, s1].") == []
