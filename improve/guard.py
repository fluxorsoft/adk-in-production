"""The file-path guard: what the improvement loop may change, and what it may never touch.

The proposer (an ADK agent) may propose new text for an agent INSTRUCTION, or for the TEXT of a rubric. It may never
change code, tests, eval cases, the held-out set, thresholds, judge models or which criteria run. Every proposed
change passes through check_change() before it is even written as a candidate; a refusal is recorded, not retried.
"""
from __future__ import annotations

import json
from pathlib import PurePosixPath

INSTRUCTIONS = "wrenfield/instructions/"          # *.txt: one file per agent instruction
RUBRIC_CONFIGS = "evals/"                         # *.config.json: rubric TEXT only
NEVER = ("tests/", "improve/", "evals/heldout", ".github/", "scripts/", "labs/")


class ChangeRefused(PermissionError):
    pass


def _norm(path: str) -> str:
    p = PurePosixPath(path.replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts:
        raise ChangeRefused(f"{path}: only plain repository paths")
    return str(p)


def _rubric_shape(cfg: dict) -> dict:
    """The config with every rubric's text blanked: everything that must stay identical."""
    shape = json.loads(json.dumps(cfg))
    for crit in shape.get("criteria", {}).values():
        if isinstance(crit, dict):
            for r in crit.get("rubrics", []):
                r.get("rubric_content", {}).pop("text_property", None)
    return shape


def check_change(path: str, old: str, new: str) -> str:
    """Return the normalised path if the change is allowed; raise ChangeRefused otherwise."""
    p = _norm(path)
    if p.startswith(NEVER):
        raise ChangeRefused(f"{p}: the loop never changes tests, eval cases, the held-out set or its own code")
    if p.startswith(INSTRUCTIONS) and p.endswith(".txt"):
        if not new.strip():
            raise ChangeRefused(f"{p}: an empty instruction")
        return p
    if p.startswith(RUBRIC_CONFIGS) and p.endswith(".config.json"):
        before, after = json.loads(old), json.loads(new)
        if _rubric_shape(before) != _rubric_shape(after):
            raise ChangeRefused(f"{p}: only rubric text may change (thresholds, judges, criteria, metrics are fixed)")
        return p
    raise ChangeRefused(f"{p}: not an instruction file or a rubric config")
