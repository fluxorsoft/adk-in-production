"""Triage rules (chapters 11 and 12): legal deadlines, and silence never closes a job."""
from datetime import date, datetime, timedelta

import pytest

from wrenfield.agents.triage import decision_of
from wrenfield.deadlines import add_working_days, after_investigation, bank_holidays, deadlines_for, is_working_day


def test_working_days_skip_weekends_and_start_the_next_day():
    fri = datetime(2026, 12, 4, 10, 0)          # a Friday
    assert add_working_days(fri, 1).date().isoformat() == "2026-12-07"   # Monday
    assert add_working_days(fri, 10).date().isoformat() == "2026-12-18"


def test_bank_holidays_are_not_working_days():
    # SI 2025/1042 reg 2: not a weekend, Christmas Day, Good Friday or a bank holiday in England and Wales.
    # A report on Saturday 26 Dec 2026: Mon 28 Dec (Boxing Day substitute) and Fri 1 Jan 2027 do not count.
    sat = datetime(2026, 12, 26, 11, 0)
    assert deadlines_for("damp_and_mould", sat) == {"investigate_by": "2027-01-12"}
    assert not is_working_day(date(2026, 12, 28)) and not is_working_day(date(2027, 1, 1))
    assert not is_working_day(date(2026, 12, 25))                       # Christmas Day
    assert not is_working_day(date(2027, 3, 26))                        # Good Friday 2027
    assert is_working_day(date(2026, 12, 29))


def test_the_bundled_list_is_england_and_wales_and_fails_loudly_past_its_end():
    hols = bank_holidays()
    assert date(2026, 8, 31) in hols                                    # summer bank holiday (England and Wales)
    assert date(2026, 8, 3) not in hols                                 # Scotland's summer holiday is not
    with pytest.raises(ValueError, match="refresh_bank_holidays"):
        is_working_day(next(d for d in (max(hols) + timedelta(days=n) for n in range(10, 20)) if d.weekday() < 5))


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
