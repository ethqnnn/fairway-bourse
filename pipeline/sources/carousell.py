"""Asking prices from public Carousell listings in Singapore, Malaysia and the Philippines.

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

from classify import class_of, club_currency, club_of, plausible_price, posted_from_age
from fx import convert
from sources.firecrawl import scrape_json

# One entry per Carousell site. Each is switched on separately in data/sources.json.
MARKETS = {
    "sg": {"config": "carousell", "source_id": "carousell", "country": "SG", "currency": "SGD", "site": "https://www.carousell.sg",
           "queries": ["golf club membership", "country club membership", "sicc membership", "sentosa golf membership",
                       "tanah merah country club membership", "laguna national membership", "seletar country club membership",
                       "warren golf membership", "orchid country club membership", "changi golf club membership", "keppel club membership"]},
    "my": {"config": "carousell_my", "source_id": "carousell-my", "country": "MY", "currency": "MYR", "site": "https://www.carousell.com.my",
           "queries": ["golf membership", "golf club membership for sale", "klgcc membership", "saujana golf membership",
                       "tropicana golf membership", "glenmarie golf membership"]},
    "ph": {"config": "carousell_ph", "source_id": "carousell-ph", "country": "PH", "currency": "PHP", "site": "https://www.carousell.ph",
           "queries": ["golf share", "golf club share for sale", "country club share", "wack wack share", "valley golf share"]},
}
QUERIES = MARKETS["sg"]["queries"]  # kept for older callers

SCHEMA = {
    "type": "object",
    "properties": {"listings": {"type": "array", "items": {"type": "object", "properties": {
        "title": {"type": "string"},
        "price": {"type": "number", "description": "Asking price as a plain number in the listing's currency"},
        "posted_ago": {"type": "string", "description": "Relative age as shown, e.g. '3 days ago'. Empty if not shown."},
        "url": {"type": "string", "description": "Link to the listing page"},
    }, "required": ["title", "price"]}}},
    "required": ["listings"],
}
PROMPT = ("Extract every product listing in the search results. For each: the listing title, the asking price as a number (no currency sign), "
          "the relative posted age exactly as displayed (e.g. '3 days ago'), and the listing URL. Do not include seller names or phone numbers.")


STATE = Path(__file__).resolve().parents[2] / "data" / "state_carousell_seen.json"


def to_events(raw: list[dict], seen: date, source_url: str, memory: dict | None = None, market: str = "sg") -> list[dict]:
    """memory maps a listing key to the posted date fixed the first time we saw it,
    so a listing seen again next week is recognised as the same entry.
    Prices are recorded in the club's own currency; a Johor club advertised in S$
    is converted at this week's rate and keeps its original price in the entry."""
    memory = {} if memory is None else memory
    mk = MARKETS[market]
    events = []
    for item in raw:
        title = (item.get("title") or "").strip()
        price = item.get("price", item.get("price_sgd"))
        club = club_of(title, mk["country"])
        if not club or not plausible_price(price, mk["currency"]):
            continue
        cur = club_currency(club)
        orig = None
        if cur != mk["currency"]:
            orig = {"price": int(round(float(price))), "currency": mk["currency"]}
            price = convert(float(price), mk["currency"], cur)
            if price is None or not plausible_price(price, cur):
                continue
        cls, note = class_of(club, title)
        url = (item.get("url") or "").split("?")[0].split("#")[0]
        m = re.search(r"-(\d{6,})/?$", url)
        listing_id = m.group(1) if m else None
        key = listing_id or url or f"{title.lower()}|{int(round(float(price)))}"
        if key not in memory:
            memory[key] = posted_from_age(item.get("posted_ago"), seen) or seen.isoformat()
        posted = memory[key]
        e = {
            "type": "ask", "club_id": club, "class_uid": cls, "price": int(round(float(price))), "currency": cur,
            "posted": posted, "observed": seen.isoformat(), "source_id": mk["source_id"],
            "source_url": url or source_url, "listing_id": listing_id, "includes_transfer_fee": None, "detail": note,
        }
        if orig:
            e["original"] = orig
            e["detail"] = (note + "; " if note else "") + f"Advertised in {orig['currency']}"
        events.append(e)
    return events


def fetch(seen: date, market: str = "sg") -> list[dict]:
    memory = json.loads(STATE.read_text()) if STATE.exists() else {}
    mk = MARKETS[market]
    out = []
    for q in mk["queries"]:
        url = f"{mk['site']}/search/{quote(q)}"
        data = scrape_json(url, SCHEMA, PROMPT)
        out.extend(to_events(data.get("listings") or [], seen, url, memory, market))
    STATE.write_text(json.dumps(memory, indent=1, ensure_ascii=False))
    return out
