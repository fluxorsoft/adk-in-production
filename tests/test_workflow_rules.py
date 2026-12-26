"""Triage rules (chapters 11 and 12): legal deadlines, and silence never closes a job."""
from datetime import datetime

from wrenfield.agents.triage import decision_of
from wrenfield.deadlines import add_working_days, after_investigation, deadlines_for


def test_working_days_skip_weekends_and_start_the_next_day():
    fri = datetime(2026, 12, 4, 10, 0)          # a Friday
    assert add_working_days(fri, 1).date().isoformat() == "2026-12-07"   # Monday
    assert add_working_days(fri, 10).date().isoformat() == "2026-12-18"


def test_deadlines_per_category():
    t = datetime(2026, 12, 7, 9, 30)
    assert deadlines_for("emergency", t) == {"make_safe_by": "2026-12-08T09:30"}
    assert deadlines_for("damp_and_mould", t) == {"investigate_by": "2026-12-21"}
    assert deadlines_for("routine", t) == {}
    assert after_investigation(t) == {"written_summary_by": "2026-12-10", "safety_work_by": "2026-12-14"}


def test_anything_but_approve_or_reject_is_a_timeout():
    assert decision_of({"result": "approve", "by": "surveyor-07"}) == ("approve", "surveyor-07")
    assert decision_of("Reject") == ("reject", "unknown")
    for odd in ("", "yes", "ok", None, {"result": "maybe"}, {"by": "x"}):
        assert decision_of(odd)[0] == "timeout"
