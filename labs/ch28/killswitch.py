"""Chapter 28, the kill switch, live on the free tier.

  python labs/ch28/killswitch.py

One tenant call on the repairs line. The agent looks the tenancy up and asks a call handler to confirm a repair job.
While the handler is looking, the duty manager turns the kill switch on from another process. The handler's
approval no longer raises the job; the tenant gets the fixed message and the call goes to the hand-over queue.
The tenant says more: still the fixed message, and no model call. The switch goes off; the next call is served
as normal.
"""
import asyncio
import subprocess
import sys

from google.adk import Runner
from google.adk.apps import App
from google.adk.sessions import InMemorySessionService
from google.adk.tools.tool_confirmation import ToolConfirmation

from wrenfield import killswitch
from wrenfield.agents import repairs_line
from wrenfield.guard import RepairsLineGuard
from wrenfield.runner import answer, text, turn, usage_line
from wrenfield.tools import JOBS

FIRST = "Hello, it's 16 Example Road, AB1 2CD. Black mould is spreading on my bedroom wall."
MORE = "Also the window frame is wet every morning. Can you send someone this week?"
LATER = "Hi, it's 16 Example Road, AB1 2CD again. Separate problem: the kitchen tap drips all the time."


def duty_manager(*args: str) -> None:   # a separate process, as the duty manager's own screen would be
    out = subprocess.run([sys.executable, "-m", "wrenfield.killswitch", *args], capture_output=True, text=True)
    print(f"  duty manager: python -m wrenfield.killswitch {' '.join(args)}\n{out.stdout.rstrip()}")


async def call(runner, svc, words, handler_answers=True, switch_before_answer=False):
    s = await svc.create_session(app_name="repairs_line", user_id="tenant")
    print(f"  tenant: {words}")
    _, pending = await turn(runner, "tenant", s.id, text(words))
    for fc in pending:
        if switch_before_answer:
            duty_manager("on", "--by", "duty-manager-1", "--why", "wrong priorities seen in this morning's calls")
        if handler_answers:
            print("  call-handler-3 checks the job on screen and APPROVES it")
            await turn(runner, "tenant", s.id, answer(fc.id, fc.name, ToolConfirmation(
                confirmed=True, payload={"by": "call-handler-3"}).model_dump()))
    return s


async def main() -> None:
    killswitch.queue_file().unlink(missing_ok=True)
    killswitch.switch(False, by="lab")
    svc = InMemorySessionService()
    app = App(name="repairs_line", root_agent=repairs_line.build(),
              plugins=[killswitch.KillSwitch(), RepairsLineGuard()])   # the switch first
    runner = Runner(app=app, session_service=svc)

    print("\n=== 1. switch off; a call starts; the switch goes on while the handler is checking the job")
    duty_manager("status")
    s = await call(runner, svc, FIRST, switch_before_answer=True)
    print(f"  jobs raised: {dict(JOBS) or 'none'}")

    print("\n=== 2. the same tenant says more, switch still on")
    print(f"  tenant: {MORE}")
    await turn(runner, "tenant", s.id, text(MORE))
    print(f"  jobs raised: {dict(JOBS) or 'none'}; {usage_line()}")

    print("\n=== 3. nothing is dropped: the hand-over queue a person works through")
    duty_manager("queue")

    print("\n=== 4. switch off; the next call is served as normal")
    duty_manager("off", "--by", "duty-manager-1", "--why", "fix deployed")
    await call(runner, svc, LATER)
    print(f"  jobs raised: {dict(JOBS) or 'none'}; {usage_line()}")


asyncio.run(main())
