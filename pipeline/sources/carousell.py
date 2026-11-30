"""Asking prices from public Carousell listings.

Stores only: club, membership class, price, posted date, listing link.
Never stores seller names, usernames or phone numbers.

Before relying on this source long term, read Carousell's terms of service.
If they object, switch this adapter off in sources.json and rely on listings
that sellers and brokers submit directly.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote

from classify import class_of, club_of, plausible_price, posted_from_age
from sources.firecrawl import scrape_json

QUERIES = [
    "golf club membership", "country club membership", "sicc membership", "sentosa golf membership",
    "tanah merah country club membership", "laguna national membership", "seletar country club membership",
    "warren golf membership", "orchid country club membership", "changi golf club membership", "keppel club membership",
]

SCHEMA = {
    "type": "object",
    "properties": {"listings": {"type": "array", "items": {"type": "object", "properties": {
        "title": {"type": "string"},
        "price_sgd": {"type": "number"},
        "posted_ago": {"type": "string", "description": "Relative age as shown, e.g. '3 days ago'. Empty if not shown."},
        "url": {"type": "string", "description": "Link to the listing page"},
    }, "required": ["title", "price_sgd"]}}},
    "required": ["listings"],
}
PROMPT = ("Extract every product listing in the search results. For each: the listing title, the asking price in SGD as a number, "
          "the relative posted age exactly as displayed (e.g. '3 days ago'), and the listing URL. Do not include seller names or phone numbers.")


STATE = Path(__file__).resolve().parents[2] / "data" / "state_carousell_seen.json"


def to_events(raw: list[dict], seen: date, source_url: str, memory: dict | None = None) -> list[dict]:
    """memory maps a listing key to the posted date fixed the first time we saw it,
    so a listing seen again next week is recognised as the same entry."""
    memory = {} if memory is None else memory
    events = []
    for item in raw:
        title = (item.get("title") or "").strip()
        price = item.get("price_sgd")
        club = club_of(title)
        if not club or not plausible_price(price):
            continue
        cls, note = class_of(club, title)
        url = (item.get("url") or "").split("?")[0].split("#")[0]
        m = re.search(r"-(\d{6,})/?$", url)
        listing_id = m.group(1) if m else None
        key = listing_id or url or f"{title.lower()}|{int(round(float(price)))}"
        if key not in memory:
            memory[key] = posted_from_age(item.get("posted_ago"), seen) or seen.isoformat()
        posted = memory[key]
        events.append({
            "type": "ask", "club_id": club, "class_uid": cls, "price": int(round(float(price))), "currency": "SGD",
            "posted": posted, "observed": seen.isoformat(), "source_id": "carousell",
            "source_url": url or source_url, "listing_id": listing_id, "includes_transfer_fee": None, "detail": note,
        })
    return events


def fetch(seen: date) -> list[dict]:
    memory = json.loads(STATE.read_text()) if STATE.exists() else {}
    out = []
    for q in QUERIES:
        url = f"https://www.carousell.sg/search/{quote(q)}"
        data = scrape_json(url, SCHEMA, PROMPT)
        out.extend(to_events(data.get("listings") or [], seen, url, memory))
    STATE.write_text(json.dumps(memory, indent=1, ensure_ascii=False))
    return out
