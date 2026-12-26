"""Chapter 3, ADK from zero: one agent, one tool, one turn, and every event the runner yields, printed as it is.

An agent is a model + an instruction + tools. The runner runs a turn in a session and yields events: the model's
function call, the tool's result, the model's answer. Everything ADK does is in those events.
"""
import asyncio

from google.adk import Agent, Runner
from google.adk.sessions import InMemorySessionService

from wrenfield import settings
from wrenfield.runner import count_usage, text, usage_line
from wrenfield.tools import look_up_tenancy

agent = Agent(name="hello_repairs", model=settings.MODEL, tools=[look_up_tenancy],
              instruction="You answer Wrenfield Homes' repairs line. Look up the caller's tenancy, then say which "
                          "block their home is in. One sentence.")


async def main():
    svc = InMemorySessionService()
    runner = Runner(agent=agent, app_name="hello", session_service=svc)
    s = await svc.create_session(app_name="hello", user_id="tenant-1")
    print(f"session {s.id[:8]}..., model {settings.MODEL}\n")
    n = 0
    async for ev in runner.run_async(user_id="tenant-1", session_id=s.id,
                                     new_message=text("Hi, it's 14 Example Road, AB1 2CD. Which block am I in?")):
        n += 1
        count_usage(ev)
        print(f"event {n}: author={ev.author} invocation={ev.invocation_id[:10]}... final={ev.is_final_response()}")
        for p in ev.content.parts if ev.content and ev.content.parts else []:
            if p.function_call:
                print(f"   function_call  {p.function_call.name}({dict(p.function_call.args)})")
            if p.function_response:
                print(f"   function_response  {p.function_response.name} -> {p.function_response.response}")
            if p.text:
                print(f"   text  {p.text.strip()}")
        if ev.usage_metadata:
            um = ev.usage_metadata
            print(f"   usage  in {um.prompt_token_count}, out {um.candidates_token_count}")
    s = await svc.get_session(app_name="hello", user_id="tenant-1", session_id=s.id)
    print(f"\nthe session now holds {len(s.events)} events (the user's message is one of them)")
    print(usage_line())


asyncio.run(main())
