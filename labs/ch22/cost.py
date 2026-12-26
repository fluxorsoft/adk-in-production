"""Chapter 22: what the labs spent, and what a day of real calls would cost at list prices.

Every lab prints a `tokens:` line (usage metadata added up from the events). This script collects them from the
recorded outputs, lists every 429 the labs met, and prices a day of calls.

Prices: Gemini API pricing page, https://aistudio.google.com/docs/pricing (ai.google.dev/gemini-api/docs/pricing
redirects there), read 2026-12-26, Standard tier, USD per 1M tokens. Prices change: read the page again before you
quote them. On the free tier all of these are "Free of charge", and the page says free-tier data is "Used to improve
our products": another reason the labs use invented data only.
"""
import re
import sys
from pathlib import Path

PRICES = {  # model: (input, output) USD per 1M tokens, paid tier, text
    "gemini-3.5-flash-lite": (0.30, 2.50),
    "gemini-3.1-flash-lite": (0.25, 1.50),
    "gemini-embedding-2": (0.20, 0.0),
}
LIVE_PER_MIN = {"audio in": 0.005, "audio out": 0.018}  # gemini-3.8-live, USD per minute
TOKENS = re.compile(r"tokens: (\d+) model calls, input (\d+), output (\d+), thinking (\d+), total (\d+)")
QUOTA = re.compile(r"429|RESOURCE_EXHAUSTED|quotaId\W+(\w+)")


def usd(n_in, n_out, model="gemini-3.5-flash-lite"):
    pi, po = PRICES[model]
    return n_in / 1e6 * pi + n_out / 1e6 * po


def main(root="labs"):
    print("== 1. tokens per lab (from the recorded outputs)")
    tot = [0, 0, 0, 0]
    for f in sorted(Path(root).glob("ch*/*.out.txt")):
        if f.parent.name == "ch22":
            continue
        rows = [tuple(map(int, m.groups()[:4])) for m in TOKENS.finditer(f.read_text(errors="ignore"))]
        if not rows:
            continue
        calls, n_in, n_out, think = (sum(r[i] for r in rows) for i in range(4))
        tot = [tot[0] + calls, tot[1] + n_in, tot[2] + n_out, tot[3] + think]
        print(f"  {str(f.relative_to(root)):28} {calls:4} calls  in {n_in:7,}  out {n_out:6,}  "
              f"${usd(n_in, n_out):.4f} at list price")
    print(f"  {'all labs':28} {tot[0]:4} calls  in {tot[1]:7,}  out {tot[2]:6,}  thinking {tot[3]}  "
          f"${usd(tot[1], tot[2]):.4f} at list price (paid tier); $0 on the free tier")
    print("  not in this sum: ch14 (Live, billed by audio minute) and ch20 (adk eval reports token_usage_v1 per case,")
    print("  and the judge's and simulator's calls are not in the agent's events)")

    print("\n== 2. free-tier limits the labs met (429s in the recorded outputs)")
    seen = 0
    for f in sorted(Path(root).glob("ch*/*.out.txt")):
        if f.parent.name == "ch22":
            continue
        for line in f.read_text(errors="ignore").splitlines():
            if QUOTA.search(line):
                seen += 1
                print(f"  {f.parent.name}: {line.strip()[:200]}")
    print(f"  {seen} line(s)")

    print("\n== 3. a day on the repairs line at list prices (paid tier)")
    # Per-turn sizes measured in the labs: ch15 policy answers (5 questions), ch06 repairs line (5 conversations).
    per = {"policy question (ch15)": (5773 / 5, 417 / 5),
           "repair report with confirmation (ch06)": (10359 / 5, 806 / 5)}
    for name, (n_in, n_out) in per.items():
        for model in ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite"):
            day = usd(n_in * 1000, n_out * 1000, model)
            print(f"  1,000 x {name:40} on {model:22} ${day:6.2f} a day, ${day * 30:7.2f} a month")
    voice = 1000 * (3 * LIVE_PER_MIN["audio in"] + 1 * LIVE_PER_MIN["audio out"])
    print(f"  1,000 voice calls (3 min caller audio, 1 min agent audio) on gemini-3.8-live  ${voice:6.2f} a day")
    print("  embeddings: 6 policy passages + 1 per question, about 50 tokens each: under $0.01 a day")


main(*sys.argv[1:])
