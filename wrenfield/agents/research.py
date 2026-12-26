"""Deep research on Block C (chapter 16): three researchers in parallel, a synthesis, then a surveyor reviews the
findings. Research is advice for a person, never an action by itself. Invented evidence for an invented block.
"""
from __future__ import annotations

import asyncio
import time

from google.adk import Agent, Context, Event, Workflow
from google.adk.events import RequestInput
from google.adk.workflow import node

from .. import settings

EVIDENCE = {
    "repairs": """Block C damp and mould reports, last 24 months (flat, floor, facing, reports):
C1 ground north 5 | C2 ground south 0 | C3 first north 4 | C4 first south 1 | C5 second north 6 | C6 second south 0
C7 third north 3 | C8 third south 1. Every north flat had mould in the bedroom on the outside wall.
Repairs done each time: mould wash and stain-block paint. Average 7 weeks until the next report.""",
    "fans": """Extract fan survey, Block C, March 2026: kitchens and bathrooms in all 8 flats have fans.
Fans working: C1 no, C2 yes, C3 no, C4 yes, C5 no, C6 yes, C7 yes, C8 yes. Two tenants said the fan was 'too noisy
so we switch it off at the isolator'. No trickle vents in the north bedrooms; south bedrooms have them.""",
    "building": """Building notes, Block C (1968, concrete frame): north elevation has continuous concrete balcony slabs
that pass through the outside wall (cold bridges). Thermal images from February 2026 show the north bedroom wall
next to the slab 4 to 6 C colder than the rest of the wall. External wall insulation was fitted on the south
elevation only, in 2009.""",
}


def researcher(topic: str, model=None) -> Agent:
    return Agent(name=f"research_{topic}", model=model or settings.model_chain(), output_key=f"finding_{topic}",
                 instruction=("You are a building researcher. From ONLY the evidence below, list what it suggests "
                              "about why mould keeps coming back in Block C. Quote the numbers. Say what the "
                              f"evidence cannot show. Evidence:\n{EVIDENCE[topic]}"))


def build(model=None) -> Workflow:
    synth = Agent(
        name="synthesis", model=model or settings.model_chain(), output_key="findings",
        instruction=("Combine the three researchers' notes into findings for a surveyor. For each likely cause: the "
                     "evidence for it, confidence (high/medium/low), and what a surveyor should check on site. Do "
                     "NOT recommend blaming tenants. End with 'Open questions'.\nRepairs: {finding_repairs}\n"
                     "Fans: {finding_fans}\nBuilding: {finding_building}"))

    @node(rerun_on_resume=True)
    async def investigate(ctx: Context, node_input: str):
        t0 = time.time()
        await asyncio.gather(*[ctx.run_node(researcher(t, model), node_input=node_input, use_sub_branch=True)
                               for t in EVIDENCE])
        yield Event(state={"research_seconds": round(time.time() - t0, 1)},
                    message=f"Three researchers finished in parallel in {time.time() - t0:.1f} s.")

    def review(findings: str):
        yield RequestInput(message=("SURVEYOR REVIEW. These are research findings, not decisions. Answer "
                                    "'accept', or what you dispute.\n\n" + findings))

    def record(node_input):
        words = node_input.get("result") if isinstance(node_input, dict) else node_input
        yield Event(state={"surveyor_review": words},
                    message=f"Surveyor's review recorded: {words}. Any works order is raised by a person.")

    return Workflow(name="block_c", edges=[("START", investigate, synth, review, record)])
