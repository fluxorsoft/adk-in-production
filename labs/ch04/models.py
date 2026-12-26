"""Chapter 4: is the key there, which models does it see, and does each model in the chain answer?

Never prints the key. One short request per model (the free tier counts every request).
"""
import re
import time

from google import genai

from wrenfield import settings

if not settings.has_key():
    raise SystemExit("no GEMINI_API_KEY: the labs will use Ollama only (README step 4)")
client = genai.Client()
names = sorted(m.name.removeprefix("models/") for m in client.models.list())
print(f"the key sees {len(names)} models")
for family in ("flash-lite", "live", "embedding", "tts"):
    print(f"  {family:10s}: {', '.join(n for n in names if family in n)[:400]}")

print("\none request each (a 429 here is the free tier's daily cap for that model)")
for model in (settings.MODEL, settings.FALLBACK_MODEL, "gemini-3.6-flash"):
    t0 = time.time()
    try:
        r = client.models.generate_content(model=model, contents="Say OK.",
                                           config={"http_options": {"retry_options": {"attempts": 1}}})
        print(f"  {model:24s} answered {r.text.strip()[:20]!r} in {time.time() - t0:.1f} s "
              f"({r.usage_metadata.total_token_count} tokens)")
    except Exception as e:   # noqa: BLE001  (we want to see the error text, whatever it is)
        msg = str(e).replace("\n", " ")
        print(f"  {model:24s} {type(e).__name__}: {msg[:120]}")
        for key in ("quotaId", "quotaValue", "model", "retryDelay"):   # the parts of a 429 that say which limit
            m = re.search(rf"'{key}': '([^']+)'", msg)
            if m:
                print(f"  {'':24s}   {key} = {m.group(1)}")
