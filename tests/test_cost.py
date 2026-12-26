"""The cost lab (ch22) reads the `tokens:` line every lab prints: the two must keep the same shape."""
import re
from collections import Counter

from wrenfield import runner

TOKENS = re.compile(r"tokens: (\d+) model calls, input (\d+), output (\d+), thinking (\d+), total (\d+)")


def test_usage_line_matches_the_cost_lab(monkeypatch):
    monkeypatch.setattr(runner, "USAGE", Counter(model_calls=3, input_tokens=120, output_tokens=30, total_tokens=150))
    m = TOKENS.search(runner.usage_line())
    assert m and m.groups() == ("3", "120", "30", "0", "150")


def test_cost_lab_uses_the_same_pattern():
    src = open("labs/ch22/cost.py", encoding="utf-8").read()
    assert TOKENS.pattern in src
