"""Legal timescales for hazards in social housing (Awaab's Law), as the triage graph puts them in state.

From GOV.UK "Awaab's Law: guidance for social landlords" (updated 30 November 2026), section 1.4:
* emergency hazard: investigate AND complete the relevant safety work within 24 hours of becoming aware;
* potential significant hazard (phase 1: damp and mould): investigate within 10 working days of becoming aware;
  written summary to the tenant within 3 working days of the investigation concluding; relevant safety work within
  5 working days of the investigation concluding.
Timeframes in working days begin the day after the trigger.

"Working day" is defined in the Regulations (SI 2025/1042, regulation 2): any day other than a Saturday or Sunday,
Christmas Day, Good Friday, or a bank holiday in England and Wales. The bank holidays come from GOV.UK's published
list, bundled in wrenfield/data (refresh with scripts/refresh_bank_holidays.py; nothing is fetched at run time). A
date past the end of that list raises an error rather than quietly counting a bank holiday as a working day.
Not legal advice.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

INVESTIGATE_WORKING_DAYS = 10
SUMMARY_WORKING_DAYS = 3
SAFETY_WORK_WORKING_DAYS = 5
EMERGENCY_HOURS = 24
HOLIDAYS_FILE = Path(__file__).resolve().parent / "data" / "bank_holidays_england_wales.json"


@lru_cache(maxsize=1)
def bank_holidays() -> frozenset[date]:
    events = json.loads(HOLIDAYS_FILE.read_text(encoding="utf-8"))["events"]
    return frozenset(date.fromisoformat(e["date"]) for e in events)


def is_working_day(d: date) -> bool:
    if d.weekday() >= 5:
        return False
    holidays = bank_holidays()
    if d > max(holidays):
        raise ValueError(f"{d} is past the bundled bank-holiday list (last {max(holidays)}): "
                         "run scripts/refresh_bank_holidays.py")
    # Christmas Day is named in the Regulations on its own; Good Friday is in GOV.UK's list.
    return not (d in holidays or (d.month == 12 and d.day == 25))


def add_working_days(start: datetime, days: int) -> datetime:
    """Day 1 is the next working day after `start` (weekends, Christmas Day, Good Friday and England and Wales bank
    holidays skipped). The time of day is kept."""
    d = start
    left = days
    while left > 0:
        d += timedelta(days=1)
        if is_working_day(d.date()):
            left -= 1
    return d


def deadlines_for(category: str, aware_at: datetime) -> dict[str, str]:
    """The dates the triage graph writes into state. Routine repairs have no legal hazard timescale."""
    if category == "emergency":
        return {"make_safe_by": (aware_at + timedelta(hours=EMERGENCY_HOURS)).isoformat(timespec="minutes")}
    if category == "damp_and_mould":
        return {"investigate_by": add_working_days(aware_at, INVESTIGATE_WORKING_DAYS).date().isoformat()}
    return {}


def after_investigation(concluded_at: datetime) -> dict[str, str]:
    return {"written_summary_by": add_working_days(concluded_at, SUMMARY_WORKING_DAYS).date().isoformat(),
            "safety_work_by": add_working_days(concluded_at, SAFETY_WORK_WORKING_DAYS).date().isoformat()}
