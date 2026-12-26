"""Chapter 10, graph workflows: nodes, edges, routes, state binding, a parallel step with a join; then one agent node.

Graph 1 has no model at all: every step is plain Python, so it is fast, free and the same every time.

    START -> intake -> check_postcode --valid--> (find_tenancy, open_jobs) -> join -> reply
                                     \\-invalid-> ask_again

Graph 2 puts one agent in the middle (classify) and routes on its structured answer.
"""
import asyncio
import re
import time
from typing import Literal

from google.adk import Agent, Event, Runner, Workflow
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import JoinNode
from pydantic import BaseModel

from wrenfield import settings
from wrenfield.runner import count_usage, text, usage_line
from wrenfield.tools import TENANCIES

POSTCODE = re.compile(r"\b([A-Z]{1,2}\d[A-Z\d]? ?\d[A-Z]{2})\b", re.I)


def intake(node_input: str):
    m = re.search(r"\b(\d+) Example Road", node_input)
    pc = POSTCODE.search(node_input)
    yield Event(state={"report": node_input, "house": m.group(1) if m else "",
                       "postcode": pc.group(1).upper() if pc else ""})


def check_postcode(postcode: str):                  # bound from state by its parameter name
    yield Event(route="valid" if postcode else "invalid")


def find_tenancy(postcode: str, house: str):
    t = TENANCIES.get((postcode, house))
    return {"tenancy": t["tenancy_id"] if t else None}     # a plain return value becomes the node's output


def open_jobs(house: str):
    return {"open_jobs": 1 if house == "14" else 0}


def reply(node_input: dict):                        # the join's output: each branch's output by node name
    t, j = node_input["find_tenancy"]["tenancy"], node_input["open_jobs"]["open_jobs"]
    yield Event(message=f"Tenancy {t}; open jobs: {j}.", state={"tenancy": t})


def ask_again():
    yield Event(message="I could not find a postcode. Please tell me your postcode.")


join = JoinNode(name="join")
graph1 = Workflow(name="lookup", edges=[
    ("START", intake, check_postcode),
    (check_postcode, {"valid": (find_tenancy, open_jobs), "invalid": ask_again}),
    ((find_tenancy, open_jobs), join, reply),
])


class Kind(BaseModel):
    category: Literal["emergency", "damp_and_mould", "routine"]


classify = Agent(name="classify", model=settings.model_chain(), output_schema=Kind, output_key="kind",
                 instruction="Classify this repair report: emergency (danger now), damp_and_mould, or routine. "
                             "Report: {report}")


def route(kind: dict):
    yield Event(route=kind["category"] if isinstance(kind, dict) else kind.category)


def say(label):
    def node():
        yield Event(message=f"-> {label} queue")
    node.__name__ = label
    return node


graph2 = Workflow(name="classify_and_route", edges=[
    ("START", intake, classify, route),
    (route, {"emergency": say("emergency"), "damp_and_mould": say("damp_and_mould"), "routine": say("routine")}),
])


async def run(wf, msg):
    svc = InMemorySessionService()
    r = Runner(node=wf, app_name=wf.name, session_service=svc)
    s = await svc.create_session(app_name=wf.name, user_id="u")
    t0 = time.time()
    print(f"\n  report: {msg}")
    async for ev in r.run_async(user_id="u", session_id=s.id, new_message=text(msg)):
        count_usage(ev)
        bits = []
        if ev.actions and ev.actions.route:
            bits.append(f"route={ev.actions.route}")
        if ev.actions and ev.actions.state_delta:
            bits.append(f"state+={sorted(ev.actions.state_delta)}")
        if ev.output is not None:
            bits.append(f"output={ev.output}")
        for p in ev.content.parts if ev.content and ev.content.parts else []:
            if p.text:
                bits.append(f"says {p.text.strip()!r}")
        if bits:
            print(f"    [{ev.author}] " + "; ".join(bits))
    print(f"    ({time.time() - t0:.2f} s)")


async def main():
    print("== graph 1: no model")
    await run(graph1, "Hi, 14 Example Road, AB1 2CD. The gate latch is broken.")
    await run(graph1, "Hi, my gate latch is broken.")
    print("\n== graph 2: one agent node, routes on its structured answer")
    for msg in ("There is a strong smell of gas in the kitchen at 16 Example Road, AB1 2CD.",
                "Black mould is growing behind the wardrobe at 14 Example Road, AB1 2CD.",
                "The gate latch is broken at 14 Example Road, AB1 2CD."):
        await run(graph2, msg)
    print("\n" + usage_line())


asyncio.run(main())
