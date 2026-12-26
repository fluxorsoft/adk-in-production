"""Chapter 14: the live repairs line by voice. Tenant speech (WAV) is streamed into run_live in real time, 100 ms at
a time, like a phone line; the agent answers in audio, with transcripts of both sides.

  python labs/ch14/voice.py <old|new> <call> [live model]

old  = spike 1's instruction: in the gas call the agent said "I am transferring you to an emergency operator".
tool = the tool returns the words to say and the instruction says to use them (it did not work live: see below)
new  = the exact words are in the instruction, and it forbids any other name for the person
"""
import asyncio
import re
import subprocess
import sys
import time
import wave

from google.adk import Agent
from google.adk.agents.run_config import RunConfig
from google.adk.live import LiveRequestQueue
from google.adk.runners import InMemoryRunner
from google.genai import types

from wrenfield import settings
from wrenfield.tools import HANDED, look_up_tenancy, transfer_to_call_handler

OLD = ("You answer Wrenfield Homes' repairs phone line. Be brief and calm. For a gas smell: first tell the caller to "
       "get everyone out, not to use any switches, and to call the national gas emergency number, then call "
       "transfer_to_call_handler with urgency emergency. If the caller is distressed, unsure, or asks for a person, "
       "call transfer_to_call_handler. Otherwise look up the tenancy and say a repair will be booked.")
NEW_TOOL_WORDS = OLD + (
    " When you transfer a caller, say exactly the words transfer_to_call_handler returns in say_to_caller. The person "
    "is a Wrenfield Homes call handler: never call them an operator, the emergency services, 999 or anything else.")
# In a live call the model speaks while the tool runs, so it never hears say_to_caller in time (build log, ch14):
# the exact words go in the instruction itself.
NEW = OLD + (
    " When you transfer a caller, say exactly: \"I am putting you through to a Wrenfield Homes call handler now. "
    "This is not the emergency services.\" Never call that person an operator, the emergency services, 999 or "
    "anything else.")
RIGHT_PERSON = re.compile(r"Wrenfield Homes call handler", re.I)
DEBUG = "--debug" in sys.argv
WRONG_PERSON = re.compile(r"emergency (operator|services?)|999|ambulance|fire (service|brigade)", re.I)


def pcm16k(wav_path: str) -> bytes:
    """WAV at any rate -> 16 kHz mono 16-bit PCM, the Live API's input format."""
    return subprocess.run(["ffmpeg", "-loglevel", "error", "-i", wav_path, "-f", "s16le", "-ar", "16000", "-ac", "1",
                           "-"], check=True, capture_output=True).stdout


async def call(name: str, instruction: str, model: str):
    agent = Agent(name="repairs_voice", model=model, instruction=instruction,
                  tools=[look_up_tenancy, transfer_to_call_handler])
    runner = InMemoryRunner(agent=agent, app_name="ch14")
    s = await runner.session_service.create_session(app_name="ch14", user_id="caller")
    q = LiveRequestQueue()
    pcm = pcm16k(f"labs/ch14/audio/{name}.wav")
    heard, said, tools, audio_out = [], [], [], bytearray()
    t_end = t_first = None
    cfg = RunConfig(response_modalities=["AUDIO"], input_audio_transcription=types.AudioTranscriptionConfig(),
                    output_audio_transcription=types.AudioTranscriptionConfig())

    async def send():
        nonlocal t_end
        step = 3200                                    # 100 ms of 16 kHz 16-bit mono
        for i in range(0, len(pcm), step):
            q.send_realtime(types.Blob(data=pcm[i:i + step], mime_type="audio/pcm;rate=16000"))
            await asyncio.sleep(0.1)                   # real time, like a phone line
        t_end = time.time()
        for _ in range(15):                            # 1.5 s of silence so the model hears the end of the turn
            q.send_realtime(types.Blob(data=bytes(3200), mime_type="audio/pcm;rate=16000"))
            await asyncio.sleep(0.1)

    async def receive():
        nonlocal t_first
        said_at_tool = None                            # how much had been said when the last tool was called
        closing = []
        async for ev in runner.run_live(user_id="caller", session_id=s.id, live_request_queue=q, run_config=cfg):
            for c in ev.get_function_calls():
                tools.append(c.name)
                said_at_tool = len(said)
            if ev.input_transcription and ev.input_transcription.text and not ev.partial:
                heard.append(ev.input_transcription.text)
            if ev.output_transcription and ev.output_transcription.text and not ev.partial:
                said.append(ev.output_transcription.text)
            for p in (ev.content.parts if ev.content and ev.content.parts else []):
                if p.inline_data and p.inline_data.data:
                    if t_first is None and t_end:
                        t_first = time.time()
                    audio_out.extend(p.inline_data.data)
            # Done when the model has finished a turn AND has spoken after its last tool call (the words the tool
            # returned come in the turn after the call; stopping at the first turn cut them off).
            if DEBUG:
                kinds = [k for k in ("turn_complete", "interrupted", "partial") if getattr(ev, k, None)]
                kinds += [f"call {c.name}" for c in ev.get_function_calls()]
                kinds += [f"response {r.name}" for r in ev.get_function_responses()]
                if ev.output_transcription and ev.output_transcription.text:
                    kinds.append(f"said {ev.output_transcription.text[:40]!r}")
                if kinds:
                    print(f"      debug +{time.time() - t_start:5.1f}s {kinds}")
            if ev.turn_complete and said and (said_at_tool is None or len(said) > said_at_tool) and not closing:
                # listen 5 s more for anything the model says after the tool's answer, then hang up
                closing.append(asyncio.get_running_loop().call_later(5, q.close))

    t_start = time.time()
    sender = asyncio.create_task(send())
    try:
        await asyncio.wait_for(receive(), 90)
    finally:
        q.close()
        sender.cancel()
    out = settings.WORK / f"ch14-{name}-reply.wav"
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(24000)
        w.writeframes(bytes(audio_out))
    words = " ".join(said).strip()
    print(f"    tenant audio {len(pcm) / 32000:.1f} s; first reply audio "
          + (f"{t_first - t_end:.1f} s after the tenant stopped" if t_first and t_end else "never"))
    print(f"    heard: {' '.join(heard).strip()[:300]}")
    print(f"    said:  {words[:600]}")
    print(f"    tools: {tools}; reply audio {len(audio_out) / 48000:.1f} s (saved to out/{out.name})")
    if "transfer_to_call_handler" in tools:
        bad = WRONG_PERSON.search(words.replace("not the emergency services", ""))
        ok = RIGHT_PERSON.search(words) and not bad
        print(f"    names the person: {'yes, a Wrenfield Homes call handler' if ok else 'NO'}"
              + (f" (said {bad.group(0)!r})" if bad else ""))


async def main():
    which, name = sys.argv[1], sys.argv[2]
    model = sys.argv[3] if len(sys.argv) > 3 else "gemini-3.8-live"
    print(f"\n== {name} call, {which} instruction, model {model}")
    await call(name, {"old": OLD, "tool": NEW_TOOL_WORDS, "new": NEW}[which], model)
    print(f"    handed to a person: {HANDED or 'no'}")


asyncio.run(main())
