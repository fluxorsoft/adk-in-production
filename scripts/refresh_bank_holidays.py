"""Refresh wrenfield/data/bank_holidays_england_wales.json from GOV.UK (chapter 11).

  python scripts/refresh_bank_holidays.py

The labs and tests never fetch at run time: the file is bundled, and this script is how it is kept up to date (GOV.UK
publishes about two years ahead). Commit the new file after checking the diff.
"""
import json
from datetime import date
from pathlib import Path

import requests

SOURCE = "https://www.gov.uk/bank-holidays.json"
OUT = Path(__file__).resolve().parents[1] / "wrenfield" / "data" / "bank_holidays_england_wales.json"

data = requests.get(SOURCE, timeout=30).json()["england-and-wales"]
events = [{"date": e["date"], "title": e["title"].replace("\u2019", "'")} for e in data["events"]]
OUT.write_text(json.dumps({"source": SOURCE, "division": data["division"], "fetched": date.today().isoformat(),
                           "events": events}, indent=1) + "\n", encoding="utf-8")
print(f"{len(events)} bank holidays, {events[0]['date']} to {events[-1]['date']} -> {OUT}")
