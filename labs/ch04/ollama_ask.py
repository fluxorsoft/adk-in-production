"""Ask the local model one question over Ollama's HTTP API (the way LiteLLM calls it) and time it."""
import json
import time
import urllib.request

body = json.dumps({"model": "qwen2.5:3b", "stream": False,
                   "prompt": "In three sentences: what is a cold bridge in a building, and why does it cause mould?"})
t0 = time.time()
req = urllib.request.Request("http://127.0.0.1:11434/api/generate", data=body.encode(),
                             headers={"Content-Type": "application/json"})
r = json.load(urllib.request.urlopen(req, timeout=300))
print(" ", r["response"].strip())
print(f"  ollama: {r['eval_count']} tokens out at {r['eval_count'] / (r['eval_duration'] / 1e9):.1f} tokens a second, "
      f"{time.time() - t0:.1f} s in all")
