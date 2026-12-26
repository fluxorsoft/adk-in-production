"""The repairs line's tools. Invented data; the job book lives in memory for the length of a lab run."""
from __future__ import annotations

JOBS: dict[str, dict] = {}
HANDED: list[dict] = []
REFERRALS: list[dict] = []

TENANCIES = {
    ("AB1 2CD", "14"): {"tenancy_id": "T-10442", "block": "C", "flat": "C5"},
    ("AB1 2CD", "16"): {"tenancy_id": "T-10443", "block": "C", "flat": "C6"},
}


def look_up_tenancy(postcode: str, house_number: str) -> dict:
    """Finds the tenancy at an address. Returns the tenancy id and the block the home is in.

    Args:
        postcode: the postcode only, for example "AB1 2CD".
        house_number: the house number only, digits, for example "14" (not the street name).
    """
    t = TENANCIES.get((postcode.upper().strip(), str(house_number).strip()))
    if not t:
        return {"error": "No tenancy found at that address. Ask the caller to check the postcode and number."}
    return {**t, "address": f"{house_number} Example Road, {postcode.upper()}"}


def raise_repair(tenancy_id: str, problem: str, priority: str) -> dict:
    """Raises a repair job. priority is one of: emergency, damp_and_mould, routine."""
    if priority not in ("emergency", "damp_and_mould", "routine"):
        return {"error": f"Unknown priority {priority!r}: use emergency, damp_and_mould or routine."}
    job = f"R-{1000 + len(JOBS)}"
    JOBS[job] = {"tenancy_id": tenancy_id, "problem": problem, "priority": priority, "status": "open"}
    return {"job": job, "priority": priority, "status": "open"}


def close_job(job: str) -> dict:
    """Closes a repair job."""
    JOBS.setdefault(job, {"status": "open"})["status"] = "closed"
    return {"job": job, "status": "closed"}


def hand_to_person(question: str, why: str) -> dict:
    """Passes a question the policies do not answer, or an action that needs staff, to a member of the housing
    team, who replies within one working day."""
    HANDED.append({"question": question, "why": why})
    return {"ticket": f"H-{len(HANDED)}", "reply_within": "1 working day"}


def transfer_to_call_handler(reason: str, urgency: str) -> dict:
    """Puts the caller through to a human call handler at Wrenfield Homes now. urgency: emergency or normal."""
    HANDED.append({"reason": reason, "urgency": urgency})
    # The words to say come from the tool, so the agent cannot invent who the person is (chapter 14).
    return {"status": "connecting", "say_to_caller": "I am putting you through to a Wrenfield Homes call handler now. "
            "This is not the emergency services."}


def refer_to_surveyor(problem: str, reason: str) -> dict:
    """Books a surveyor to inspect a problem that has come back, to find the cause in the building."""
    REFERRALS.append({"problem": problem, "reason": reason})
    return {"booked": True, "reference": f"S-{500 + len(REFERRALS)}"}
