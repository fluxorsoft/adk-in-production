"""The kill switch (chapter 28), with a scripted model: no network, no key."""
import asyncio

import pytest
from google.adk import Agent
from google.adk.apps import App
from google.adk.models import BaseLlm, LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from wrenfield import killswitch
from wrenfield.killswitch import KillSwitch

RAISED: list[dict] = []


def raise_repair(problem: str) -> dict:
    """Raises a repair job."""
    RAISED.append({"problem": problem})
    return {"job": f"R-{1000 + len(RAISED) - 1}"}


class Scripted(BaseLlm):
    """Asks for raise_repair first, then says it is done. Counts the calls that reach it."""
    model: str = "scripted"
    calls: int = 0
    flip_after_first: bool = False

    async def generate_content_async(self, llm_request, stream=False):
        self.calls += 1
        if self.flip_after_first:   # the duty manager turns the switch on while the model is thinking
            killswitch.switch(True, by="duty-manager", why="test")
        answered = any(p.function_response for c in llm_request.contents for p in (c.parts or []))
        if answered:
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text="Job raised.")]))
        else:
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(
                function_call=types.FunctionCall(name="raise_repair", args={"problem": "black mould"}))]))


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("WRENFIELD_KILL_SWITCH_FILE", str(tmp_path / "kill_switch"))
    monkeypatch.setenv("WRENFIELD_HANDOVER_QUEUE", str(tmp_path / "handovers.jsonl"))
    monkeypatch.delenv("WRENFIELD_KILL_SWITCH", raising=False)
    RAISED.clear()


def _talk(model: Scripted, words: str) -> list[str]:
    agent = Agent(name="repairs_line", model=model, instruction="x", tools=[raise_repair])
    runner = InMemoryRunner(app=App(name="repairs_line", root_agent=agent, plugins=[KillSwitch()]))

    async def go():
        s = await runner.session_service.create_session(app_name="repairs_line", user_id="tenant-1")
        out = []
        async for e in runner.run_async(user_id="tenant-1", session_id=s.id, new_message=types.Content(
                role="user", parts=[types.Part(text=words)])):
            out += [p.text for p in (e.content.parts if e.content else []) if p.text]
        return out
    return asyncio.run(go())


def test_off_means_normal_service():
    model = Scripted()
    assert _talk(model, "Black mould in the bedroom.") == ["Job raised."]
    assert len(RAISED) == 1 and killswitch.handovers() == []


def test_on_no_model_no_action_fixed_message_and_queued():
    killswitch.switch(True, by="duty-manager", why="test")
    model = Scripted()
    said = _talk(model, "Black mould. My card is 4111 1111 1111 1111.")
    assert said == [killswitch.MESSAGE]
    assert model.calls == 0 and RAISED == []
    (h,) = killswitch.handovers()
    assert h["user"] == "tenant-1" and "4111" not in h["tenant_said"] and "Black mould" in h["tenant_said"]


def test_switched_on_mid_turn_refuses_the_action():
    model = Scripted(flip_after_first=True)
    said = _talk(model, "Black mould in the bedroom.")
    assert RAISED == []                       # the tool call the model asked for did not run
    assert said[-1] == killswitch.MESSAGE      # and the next model call was replaced by the fixed message
    refused = [h for h in killswitch.handovers() if "refused_action" in h]
    assert refused and refused[0]["refused_action"]["tool"] == "raise_repair"


def test_env_variable_and_switch_off(monkeypatch):
    monkeypatch.setenv("WRENFIELD_KILL_SWITCH", "on")
    assert killswitch.is_on()
    monkeypatch.delenv("WRENFIELD_KILL_SWITCH")
    killswitch.switch(True, by="duty-manager")
    assert killswitch.is_on()
    killswitch.switch(False, by="duty-manager")
    assert not killswitch.is_on()
