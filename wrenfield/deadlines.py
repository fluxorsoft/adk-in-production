"""Legal timescales for hazards in social housing (Awaab's Law), as the triage graph puts them in state.

From GOV.UK "Awaab's Law: guidance for social landlords" (updated 30 November 2026), section 1.4:
* emergency hazard: investigate AND complete the relevant safety work within 24 hours of becoming aware;
* potential significant hazard (phase 1: damp and mould): investigate within 10 working days of becoming aware;
  written summary to the tenant within 3 working days of the investigation concluding; relevant safety work within
  5 working days of the investigation concluding.
Timeframes in working days begin the day after the trigger. The guidance does not define bank holidays; this
lab skips weekends only. A real system uses the published bank-holiday list. Not legal advice.
"""
from __future__ import annotations

from datetime import datetime, timedelta

INVESTIGATE_WORKING_DAYS = 10
SUMMARY_WORKING_DAYS = 3
SAFETY_WORK_WORKING_DAYS = 5
EMERGENCY_HOURS = 24


def add_working_days(start: datetime, days: int) -> datetime:
    """Day 1 is the next working day after `start` (weekends skipped). The time of day is kept."""
    d = start
    left = days
    while left > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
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
