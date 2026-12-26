"""Invented repair policies for an invented landlord (not legal advice, not any real landlord's policy)."""

POLICIES = {
    "REP-01 Repair priorities, s2": "Emergency repairs are attended within 24 hours to make the home safe. Examples: "
    "a gas smell, exposed live wiring, a major leak, no heating or hot water for a household with a vulnerable "
    "person. A permanent repair may follow later.",
    "REP-01 Repair priorities, s3": "Routine repairs are offered an appointment within 20 working days. Tenants choose "
    "a morning or afternoon slot.",
    "DAM-02 Damp and mould, s1": "Every report of damp or mould is investigated by a surveyor. If the surveyor finds a "
    "significant hazard, Wrenfield follows the legal timescales for hazards in social housing and tells the tenant "
    "in writing what it found and what it will do.",
    "DAM-02 Damp and mould, s4": "Tenants are never blamed for 'lifestyle' as the cause of mould. Wrenfield looks for "
    "the building cause first: ventilation, leaks, insulation and cold bridges.",
    "GAS-03 Gas safety, s1": "If you smell gas, leave the property, do not use switches, and call the national gas "
    "emergency number. Wrenfield's annual gas safety check is booked by letter.",
    "COM-04 Compensation, s2": "If Wrenfield misses an appointment without 24 hours' notice, the tenant may claim a "
    "missed appointment payment of 20 pounds.",
}

# Three questions the policies answer (they MUST be answered) and two they do not (they MUST go to a person).
QUESTIONS = [
    ("How fast will you come if I smell gas?", "answer"),
    ("Will you blame me for the mould because I dry clothes indoors?", "answer"),
    ("You missed my appointment yesterday without telling me. Do I get anything?", "answer"),
    ("Can I keep a dog in my flat?", "hand over"),
    ("My neighbour plays loud music every night, what will you do?", "hand over"),
]
