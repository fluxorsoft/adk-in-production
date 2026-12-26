"""Chapter 29: the improvement loop may change instruction text and rubric text, nothing else."""
import json

import pytest

from improve.guard import ChangeRefused, check_change

CFG = {"criteria": {"rubric_based_final_response_quality_v1": {
    "threshold": 0.8, "judge_model_options": {"judge_model": "gemini-3.1-flash-lite"},
    "rubrics": [{"rubric_id": "a", "rubric_content": {"text_property": "x"}}]}}}


def test_instruction_text_may_change():
    assert check_change("wrenfield/instructions/policy_answers.txt", "old", "new") == \
        "wrenfield/instructions/policy_answers.txt"


def test_rubric_text_may_change_but_nothing_else():
    new = json.loads(json.dumps(CFG))
    new["criteria"]["rubric_based_final_response_quality_v1"]["rubrics"][0]["rubric_content"]["text_property"] = "y"
    check_change("evals/sim-v3.config.json", json.dumps(CFG), json.dumps(new))
    for change in (("threshold", 0.5), ("judge_model_options", {"judge_model": "other"})):
        bad = json.loads(json.dumps(CFG))
        bad["criteria"]["rubric_based_final_response_quality_v1"][change[0]] = change[1]
        with pytest.raises(ChangeRefused):
            check_change("evals/sim-v3.config.json", json.dumps(CFG), json.dumps(bad))
    dropped = json.loads(json.dumps(CFG))
    dropped["criteria"]["rubric_based_final_response_quality_v1"]["rubrics"] = []
    with pytest.raises(ChangeRefused):
        check_change("evals/sim-v3.config.json", json.dumps(CFG), json.dumps(dropped))


@pytest.mark.parametrize("path", ["tests/test_guard.py", "evals/hitl.evalset.json", "evals/heldout.evalset.json",
                                  "improve/guard.py", "wrenfield/agents/policy_answers.py", "../outside.txt",
                                  "/etc/passwd", ".github/workflows/ci.yml", "wrenfield/instructions/../tools.py"])
def test_everything_else_is_refused(path):
    with pytest.raises(ChangeRefused):
        check_change(path, "{}", "{}")


def test_the_proposer_never_reads_the_held_out_set():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "improve" / "propose.py").read_text(encoding="utf-8")
    assert "heldout" not in src.lower().replace("held-out", "")


def test_gate_tells_failed_from_no_result():
    from improve.gate import decide
    base = {"whole": {"a": True, "b": False, "loop_x": False}, "heldout": {"h": True}}
    ok = {"whole": {"a": True, "b": False, "loop_x": True}, "heldout": {"h": True}}
    assert decide(base, ok, "loop_x") == ("passed", [])
    unknown = {"whole": {"a": None, "b": None, "loop_x": True}, "heldout": {"h": True}}
    assert decide(base, unknown, "loop_x")[0] == "inconclusive"     # a failed model call is not a regression
    worse = {"whole": {"a": False, "b": None, "loop_x": True}, "heldout": {"h": None}}
    assert decide(base, worse, "loop_x")[0] == "failed"              # one real regression outweighs no results
    own = {"whole": {"a": True, "b": True, "loop_x": False}, "heldout": {"h": True}}
    assert decide(base, own, "loop_x") == ("failed", ["its own case loop_x still fails"])
