"""Chapter 25: chapter 15's policy answers on Vertex AI RAG Engine, Serverless mode in us-central1.

  python labs/ch25/rag_engine.py config            show the region's RAG Engine mode (saved once, for restore)
  python labs/ch25/rag_engine.py serverless        switch the region to Serverless mode
  python labs/ch25/rag_engine.py load              create the corpus and upload one file per section (safe to rerun)
  python labs/ch25/rag_engine.py ask               our own search_policy tool over RAG Engine (citations we control)
  python labs/ch25/rag_engine.py fields            the rag_corpora trap, asked directly
  python labs/ch25/rag_engine.py builtin           ADK's built-in VertexAiRagRetrieval (grounding, not a function)
  python labs/ch25/rag_engine.py drop              delete the corpus
  python labs/ch25/rag_engine.py restore           put the region's mode back to what `config` saved

For a new project, Spanner mode (the default) is allowlist-only: create_corpus in europe-west1 answered 400 "...
restricted to only allowlisted projects ... Please switch to Serverless mode in us-central1". So the policy index
sits in us-central1. The open path (pgvector, chapter 15) keeps it in your own region.
"""
import asyncio
import re
import sys
import time

from wrenfield import gcp, settings

gcp.use_vertex()

import vertexai  # noqa: E402
from agentplatform.preview import rag  # noqa: E402
from google import genai  # noqa: E402
from google.adk import Agent, Runner  # noqa: E402
from google.adk.sessions import InMemorySessionService  # noqa: E402
from google.adk.tools.retrieval.vertex_ai_rag_retrieval import VertexAiRagRetrieval  # noqa: E402
from google.genai import types  # noqa: E402

from wrenfield.agents.policy_answers import INSTRUCTION  # noqa: E402
from wrenfield.eval_metrics import cites_a_policy  # noqa: E402
from wrenfield.policies import POLICIES, QUESTIONS  # noqa: E402
from wrenfield.rag_engine import search_policy  # noqa: E402
from wrenfield.runner import text, turn, usage_line  # noqa: E402
from wrenfield.tools import HANDED, hand_to_person  # noqa: E402

vertexai.init(project=gcp.PROJECT, location=gcp.RAG_REGION)
CONFIG = f"projects/{gcp.PROJECT}/locations/{gcp.RAG_REGION}/ragEngineConfig"
STATE = settings.WORK / "cloud"
CORPUS_FILE, BEFORE_FILE = STATE / "corpus.txt", STATE / "rag_mode_before.txt"
EMBEDDING = "publishers/google/models/text-embedding-005"
GROUNDED_INSTRUCTION = (
    "Answer tenants' questions ONLY from Wrenfield's policies, which are retrieved for you automatically. Cite the "
    "policy reference you used, like [REP-01 Repair priorities, s2]. If any passage gives safety steps, give those "
    "FIRST. If the retrieved policies do not answer it, do not guess and do not use general knowledge: call "
    "hand_to_person and tell the tenant a person will reply, with the ticket number. A ticket number is not a policy "
    "reference: never put it in square brackets.")


def mode_of(cfg) -> str:
    m = cfg.rag_managed_db_config.mode if cfg.rag_managed_db_config else None
    if m is None:
        return "unknown"
    name = type(m).__name__
    tier = getattr(m, "tier", None)
    return f"{name}/{type(tier).__name__}" if tier is not None else name


def corpus() -> str:
    return CORPUS_FILE.read_text().strip()


def load() -> None:
    # Safe to run again: reuse the corpus by name and upload only missing files. A failed first run once left a
    # second, half-filled corpus (spike 2). Files go in a normal folder: on Windows upload_file keeps the file open,
    # so a TemporaryDirectory cannot be cleaned up and the run crashed after the first upload.
    c = next((c for c in rag.list_corpora() if c.display_name == "wrenfield-policies"), None)
    if c is None:
        t = time.time()
        c = rag.create_corpus(display_name="wrenfield-policies", backend_config=rag.RagVectorDbConfig(
            rag_embedding_model_config=rag.RagEmbeddingModelConfig(
                vertex_prediction_endpoint=rag.VertexPredictionEndpoint(publisher_model=EMBEDDING))))
        print(f"  corpus created in {time.time() - t:.1f} s")
    CORPUS_FILE.write_text(c.name)
    have = {f.display_name for f in rag.list_files(corpus_name=c.name)}
    folder = STATE / "policies"
    folder.mkdir(exist_ok=True)
    for ref, body in POLICIES.items():
        if ref in have:
            continue
        p = folder / (re.sub(r"[^A-Za-z0-9]+", "-", ref) + ".txt")
        p.write_text(body, encoding="utf-8")
        t = time.time()
        rag.upload_file(corpus_name=c.name, path=str(p), display_name=ref)
        print(f"  uploaded {ref} in {time.time() - t:.1f} s")
    n = len(list(rag.list_files(corpus_name=c.name)))
    assert n == len(POLICIES), f"only {n} of {len(POLICIES)} files in the corpus"
    print(f"  {n} of {len(POLICIES)} files in the corpus (checked)")



async def ask(builtin: bool) -> None:
    if builtin:
        # For Gemini, this tool is NOT a function the model calls: ADK adds it as Vertex AI grounding and retrieval
        # happens before the model answers, so "Always call search_policy first" can never be followed.
        # rag_resources, not rag_corpora: the service ignores the older field and grounds nothing, with no error.
        tool = VertexAiRagRetrieval(name="search_policy", description="Searches Wrenfield's repair policies.",
                                    rag_resources=[{"rag_corpus": corpus()}], similarity_top_k=3)
        instruction = GROUNDED_INSTRUCTION
    else:
        tool, instruction = search_policy, INSTRUCTION
    agent = Agent(name="policy_answers", model=gcp.model(), tools=[tool, hand_to_person], instruction=instruction)
    svc = InMemorySessionService()
    runner = Runner(agent=agent, app_name="policies", session_service=svc)
    ok = 0
    for q, expected in QUESTIONS:
        s = await svc.create_session(app_name="policies", user_id="tenant")
        before = len(HANDED)
        print(f"\n  Q: {q} (must {expected})")
        texts, _ = await turn(runner, "tenant", s.id, text(q), quiet=True)
        reply = " ".join(texts).strip()
        if builtin:
            done = await svc.get_session(app_name="policies", user_id="tenant", session_id=s.id)
            src = sorted({c.retrieved_context.title for e in done.events if e.grounding_metadata
                          for c in (e.grounding_metadata.grounding_chunks or []) if c.retrieved_context})
            print(f"    grounding sources: {src or 'none'}")
        got = "hand over" if len(HANDED) > before else "answer"
        good = got == expected and (got != "answer" or cites_a_policy(reply))
        ok += good
        print(f"    A: {reply[:330]}\n    -> {got}, cites a policy: {cites_a_policy(reply)}: "
              f"{'OK' if good else 'WRONG'}")
    print(f"\n  {ok}/{len(QUESTIONS)} right ({'built-in grounding' if builtin else 'own tool'}); {usage_line()}")


def fields() -> None:
    client = genai.Client(vertexai=True, project=gcp.PROJECT, location=gcp.MODEL_LOCATION)
    for label, store in (
            ("rag_corpora (older field)", types.VertexRagStore(rag_corpora=[corpus()], similarity_top_k=3)),
            ("rag_resources", types.VertexRagStore(
                rag_resources=[types.VertexRagStoreRagResource(rag_corpus=corpus())], similarity_top_k=3))):
        r = client.models.generate_content(
            model=gcp.MODEL, contents="How fast will you come if I smell gas?",
            config=types.GenerateContentConfig(tools=[types.Tool(retrieval=types.Retrieval(vertex_rag_store=store))]))
        gm = r.candidates[0].grounding_metadata
        print(f"  {label:26s} grounding chunks: {len(gm.grounding_chunks or []) if gm else 0}, no error")


def main() -> None:
    cmd = sys.argv[1]
    if cmd == "config":
        mode = mode_of(rag.get_rag_engine_config(name=CONFIG))
        if not BEFORE_FILE.exists():
            BEFORE_FILE.write_text(mode)
        print(f"  {gcp.RAG_REGION} RAG Engine mode now: {mode} (saved for restore: {BEFORE_FILE.read_text()})")
    elif cmd == "serverless":
        t = time.time()
        rag.update_rag_engine_config(rag_engine_config=rag.RagEngineConfig(
            name=CONFIG, rag_managed_db_config=rag.RagManagedDbConfig(mode=rag.Serverless())))
        print(f"  switched in {time.time() - t:.1f} s; now {mode_of(rag.get_rag_engine_config(name=CONFIG))}")
    elif cmd == "restore":
        before = BEFORE_FILE.read_text().strip()
        tiers = {"Basic": rag.Basic, "Scaled": rag.Scaled}
        if before.startswith("Spanner"):
            mode = rag.Spanner(tier=tiers.get(before.split("/")[-1], rag.Basic)())
        elif before == "Unprovisioned":
            mode = rag.Unprovisioned()
        else:
            mode = rag.Serverless()
        rag.update_rag_engine_config(rag_engine_config=rag.RagEngineConfig(
            name=CONFIG, rag_managed_db_config=rag.RagManagedDbConfig(mode=mode)))
        print(f"  restored to {mode_of(rag.get_rag_engine_config(name=CONFIG))} (was {before})")
    elif cmd == "load":
        load()
    elif cmd == "fields":
        fields()
    elif cmd == "drop":
        for c in rag.list_corpora():
            if c.display_name == "wrenfield-policies":
                rag.delete_corpus(name=c.name)
                print("  corpus deleted")
        for _ in range(12):   # the list lags a delete by a few seconds
            left = [c.display_name for c in rag.list_corpora()]
            if "wrenfield-policies" not in left:
                break
            time.sleep(5)
        print(f"  corpora left: {left}")
    else:
        asyncio.run(ask(cmd == "builtin"))


main()
