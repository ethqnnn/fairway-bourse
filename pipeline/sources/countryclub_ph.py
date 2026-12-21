"""The public market board on countryclub.ph (Philippine club shares).

For each club the board shows a buying price (what buyers are offering) and,
for some clubs, a selling price (what sellers are asking), both in pesos.
- A selling price is recorded as the board's current price ("quote"), so it
  counts toward the indicative price as one voice, like a broker's board.
- A buying price on its own is recorded as a reported price (shown in the price
  history, never driving the indicative price), because a bid alone is not
  where a share would change hands.
Each page passes the source check (gate.py) before it is read.
"""
from __future__ import annotations

import re
from datetime import date

from classify import _registry, club_of
from sources.firecrawl import scrape_json

SOURCE_ID = "countryclub-ph"
URL = "https://countryclub.ph/"
SCHEMA = {
    "type": "object",
    "properties": {
        "rows": {"type": "array", "items": {"type": "object", "properties": {
            "club": {"type": "string"},
            "details": {"type": "string", "description": "The grey line under the club name, e.g. 'Golf Club - Muntinlupa - Class A - Est. 1981'"},
            "buying_php": {"type": "number", "description": "Public buying price in pesos, 0 if shown as a dash"},
            "selling_php": {"type": "number", "description": "Public selling price in pesos, 0 if shown as a dash"},
        }, "required": ["club"]}},
    },
    "required": ["rows"],
}
PROMPT = ("This page has a table called the country club market board. For every row give the club name, the grey details line "
          "under it, the 'Public buying' price and the 'Public selling' price as plain numbers in pesos (PHP 1.3M = 1300000; "
          "a dash means 0). Include every row in the table.")
CLASS_LETTER = re.compile(r"\bclass\s+([a-d])\b", re.I)


def default_class(club: str) -> tuple[str | None, str]:
    c = next((c for c in _registry()["clubs"] if c["id"] == club), None)
    if not c or not c["classes"]:
        return None, ""
    k = next((k for k in c["classes"] if k.get("default")), c["classes"][0])
    return k["uid"], k["name"]


def to_events(data: dict, seen: date) -> list[dict]:
    out, taken = [], set()
    for row in data.get("rows") or []:
        club = club_of((row.get("club") or "").strip(), "PH")
        if not club:
            continue
        uid, cls_name = default_class(club)
        if not uid or uid in taken:
            continue
        board, ours = CLASS_LETTER.search(row.get("details") or ""), CLASS_LETTER.search(cls_name)
        if board and ours and board.group(1).lower() != ours.group(1).lower():
            continue  # the board prices another share class than the one we track
        try:
            bid = int(round(float(row.get("buying_php") or 0)))
            ask = int(round(float(row.get("selling_php") or 0)))
        except (TypeError, ValueError):
            continue
        ok = lambda p: 100_000 <= p <= 1_000_000_000
        if not ok(ask) and not ok(bid):
            continue
        taken.add(uid)
        if ok(ask):
            kind, price = "quote", ask
            detail = "Selling price on a public market board" + (f" (buyers at ₱{bid:,})" if ok(bid) else "")
        else:
            kind, price, detail = "reported", bid, "Buying price on a public market board"
        out.append({
            "type": kind, "club_id": club, "class_uid": uid, "price": price, "currency": "PHP",
            "posted": seen.isoformat(), "observed": seen.isoformat(), "source_id": SOURCE_ID, "source_url": URL,
            "listing_id": f"{SOURCE_ID}:{uid}:{kind}", "includes_transfer_fee": False, "detail": detail,
        })
    return out


def fetch(seen: date) -> tuple[list[dict], list[str]]:
    data = scrape_json(URL, SCHEMA, PROMPT)
    got = to_events(data, seen)
    return got, ([] if got else ["countryclub.ph: no prices read from the board"])
