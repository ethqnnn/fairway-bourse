"""Prices from the boards that Singapore membership brokers publish.

Brokers match most buyers and sellers in this market, and three of them post
their current prices openly:

- Singolf Services: "last done" (the last completed sale they know of) and,
  where shown, the price an available seller is asking.
- Tee Up Marketing: one current price per club, local individual, including
  the transfer fee.
- Active Golf Services: a current price for each club and membership type.

A broker's current price counts toward the indicative price as one voice per
broker (see market.py). A "last done" price is kept as a sold price and shown
in the price history. ClubMarket SG is deliberately not collected: its terms
forbid scraping.
"""
from __future__ import annotations

import re
from datetime import date

from classify import club_of
from sources.firecrawl import scrape_json

BOARDS = {
    "singolf": {
        "url": "https://singolf.com/prices",
        "prompt": ("This page is a broker's table of Singapore club membership prices. For each golf club row give the club name, the "
                   "membership type (e.g. 'Local Individual'), the 'Last Done' price as price_kind 'last_sale'. If the 'Available Seller' "
                   "column shows a price (e.g. 'Yes: $356,000'), add a second row for the same club and membership with that price as "
                   "price_kind 'asking'. Skip rows with N/A or no number. Ignore social clubs and ignore the separate Laguna joining-fee "
                   "table. page_updated is the date in the 'Updated ...' note, as YYYY-MM-DD."),
        "includes_transfer_fee": None,
    },
    "teeup": {
        "url": "https://www.teeup-golf.com/how%20to%20eng.htm",
        "prompt": ("This page is a broker's list of current Singapore club membership prices. Use only the Golf table. For each club give "
                   "the club name, the membership type if a row names one (Laguna has several rows; otherwise leave it empty, which means "
                   "local individual), and the price as price_kind 'indicative'. page_updated is the 'Prices as of dd/mm/yyyy' date, "
                   "converted to YYYY-MM-DD."),
        "includes_transfer_fee": True,
    },
    "activegolf": {
        "url": "https://activegolf.com.sg/club-info-with-the-membership-price/",
        "extra_urls": ["https://activegolf.com.sg/"],  # the home page table carries Sentosa, which the club list leaves out
        "prompt": ("This page lists Singapore club memberships with their current prices. For every Singapore golf club entry give the "
                   "club name, the membership type (empty if none is shown, e.g. 'Local Individual') and the current price as price_kind "
                   "'indicative'. Skip social clubs, Malaysian clubs and entries whose price is N.A. Leave page_updated empty."),
        "includes_transfer_fee": False,
    },
}

SCHEMA = {
    "type": "object",
    "properties": {
        "page_updated": {"type": "string", "description": "YYYY-MM-DD, or empty"},
        "rows": {"type": "array", "items": {"type": "object", "properties": {
            "club": {"type": "string"},
            "membership": {"type": "string"},
            "price_sgd": {"type": "number"},
            "price_kind": {"type": "string", "enum": ["last_sale", "asking", "indicative"]},
        }, "required": ["club", "price_sgd", "price_kind"]}},
    },
    "required": ["rows"],
}

LAGUNA = re.compile(r"\blaguna\b", re.I)


def class_for(club: str, membership: str) -> str | None:
    """Maps a broker's row to one of our membership classes, or None if we don't track that type."""
    m = (membership or "").lower()
    if re.search(r"lad(y|ies)|term|heritage|silver|non-transferable|junior", m):
        return None
    social = "social" in m
    corporate = bool(re.search(r"corporate|nominee", m))
    foreign = bool(re.search(r"foreign|international", m))
    if social:
        return "FB-SG-WARREN-SOC" if club == "warren" else None
    if club == "sicc":
        return None if corporate else ("FB-SG-SICC-ORD-F" if foreign else "FB-SG-SICC-ORD-L")
    if club == "sentosa":
        if corporate:
            return None if foreign or re.search(r"\b(1|one)\b", m) else "FB-SG-SENTOSA-CORP-L"
        return "FB-SG-SENTOSA-ORD-F" if foreign else "FB-SG-SENTOSA-ORD-L"
    if club == "laguna":
        if corporate or foreign:
            return None
        if "weekday" in m:
            return "FB-SG-LAGUNA-WKDY"
        return "FB-SG-LAGUNA-FULL" if "full" in m else None
    if club == "seletar":
        return None if corporate else ("FB-SG-SELETAR-ORD-F" if foreign else "FB-SG-SELETAR-ORD-L")
    if corporate or foreign:
        return None
    return {"tmcc": "FB-SG-TMCC-ORD-L", "orchid": "FB-SG-ORCHID-GOLD-L", "warren": "FB-SG-WARREN-GOLF",
            "changi": "FB-SG-CHANGI-FULL", "keppel": "FB-SG-KEPPEL-GOLF"}.get(club)


def _board_date(s: str | None, seen: date) -> str:
    try:
        d = date.fromisoformat((s or "").strip())
    except ValueError:
        return seen.isoformat()
    return d.isoformat() if (seen - d).days >= 0 and (seen - d).days < 400 else seen.isoformat()


def to_events(source_id: str, data: dict, seen: date) -> list[dict]:
    cfg = BOARDS[source_id]
    posted = _board_date(data.get("page_updated"), seen)
    out, taken = [], set()
    for row in data.get("rows") or []:
        name = (row.get("club") or "").strip()
        club = club_of(name) or ("laguna" if LAGUNA.search(name) else None)
        try:
            price = int(round(float(row.get("price_sgd"))))
        except (TypeError, ValueError):
            continue
        if not club or not 1_000 <= price <= 3_000_000:
            continue
        uid = class_for(club, row.get("membership") or "")
        if not uid:
            continue
        kind = row.get("price_kind")
        sale = kind == "last_sale"
        key = (uid, sale)
        if key in taken:  # one price per class per board (first row wins, which is the most specific)
            continue
        taken.add(key)
        label = (row.get("membership") or "").strip()
        out.append({
            "type": "sale" if sale else "quote", "club_id": club, "class_uid": uid, "price": price, "currency": "SGD",
            "posted": posted, "observed": seen.isoformat(), "source_id": source_id, "source_url": cfg["url"],
            "listing_id": f"{source_id}:{uid}:{'last' if sale else 'board'}",
            "includes_transfer_fee": cfg["includes_transfer_fee"],
            "detail": ("Last completed sale on the broker's board" if sale else
                       ("Seller asking, via broker" if kind == "asking" else "Broker's current price"))
                      + (f" ({label})" if label else ""),
        })
    return out


def fetch(seen: date, only: list[str] | None = None) -> tuple[list[dict], list[str]]:
    events, problems = [], []
    for sid in only or BOARDS:
        cfg = BOARDS[sid]
        try:
            data = {"rows": []}
            for url in [cfg["url"]] + cfg.get("extra_urls", []):
                part = scrape_json(url, SCHEMA, cfg["prompt"])
                data["rows"] += part.get("rows") or []
                data["page_updated"] = data.get("page_updated") or part.get("page_updated")
            got = to_events(sid, data, seen)
            if not got:
                problems.append(f"{sid}: no prices read from the board")
            events += got
        except Exception as e:  # one broker failing should not stop the others
            problems.append(f"{sid}: {e}")
    return events, problems
