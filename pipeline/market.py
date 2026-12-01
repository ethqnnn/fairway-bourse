"""Turns the register and the event log into the published market view.

Method (also shown on the methodology page):
- The indicative price of a class is the median of (a) asking prices from
  individual listings posted in the last WINDOW_DAYS days and (b) the latest
  current price on each broker's published price board, if that board was
  updated in the last QUOTE_DAYS days. Each broker counts once, like one
  listing, so no single broker can outweigh the open market.
- Range is the lowest and highest counted price.
- Reported prices (press, broker year figures) and sold prices (including a
  broker's "last done") are shown as history. Once enough sold prices are
  reported, they will lead the index.
- Price per lease year = indicative price / years left on the club's
  longest-running course lease (Singapore, where leases are public).
- Every club is priced in its own country's currency. Where a market has no
  live listings or broker boards (most Philippine club shares, for example),
  the latest reported or sold price from the last REFERENCE_DAYS days is shown
  as the "last reported price", clearly labelled, and never called indicative.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from statistics import median

from ledger import load as load_events

ROOT = Path(__file__).resolve().parent.parent
WINDOW_DAYS = 180
QUOTE_DAYS = 60
REFERENCE_DAYS = 550  # about 18 months
SYMBOL = {"SGD": "S$", "MYR": "RM", "PHP": "₱", "THB": "฿", "IDR": "Rp", "VND": "₫"}


def money(n, cur="SGD") -> str:
    return "–" if n is None else f"{SYMBOL.get(cur, cur + ' ')}{n:,.0f}"


def d(s: str) -> date:
    return date.fromisoformat(s)


def years_between(a: date, b: date) -> float:
    return (b - a).days / 365.25


def _n(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def describe(cls: dict) -> None:
    """Plain-English lines saying what a class's price rests on, used on every page and in the data."""
    a, q = cls["ask_count"], cls["quote_count"]
    cls["basis_short"] = ", ".join(x for x in (_n(a, "listing") if a else "", _n(q, "broker") if q else "") if x)
    if not cls["indicative"]:
        cls["basis_line"] = None
    elif cls["counted"] == 1:
        cls["basis_line"] = "From one listing" if a else "From one broker's price board"
    else:
        both = " and ".join(x for x in (_n(a, "listing") if a else "", _n(q, "broker price") if q else "") if x)
        cur = cls.get("currency", "SGD")
        cls["basis_line"] = f"Median of {both}, {money(cls['low'], cur)} to {money(cls['high'], cur)}"


def build_market(as_of: date) -> dict:
    registry = json.loads((ROOT / "data" / "registry.json").read_text())
    events = load_events()
    sources = registry["sources"]
    countries = registry.get("countries", {"SG": {"name": "Singapore", "slug": "singapore", "currency": "SGD", "tier": "deep"}})
    order = list(countries)

    clubs = []
    for club in registry["clubs"]:
        club = dict(club)
        club.setdefault("country", "SG")
        club["currency"] = countries[club["country"]]["currency"]
        club["country_name"] = countries[club["country"]]["name"]
        lease_ends = [d(c["lease_end"]) for c in club["courses"] if c.get("lease_end")]
        club["has_lease"] = bool(lease_ends)
        if lease_ends:
            club["lease_last"] = max(lease_ends).isoformat()
            club["lease_first"] = min(lease_ends).isoformat()
            club["years_left"] = round(years_between(as_of, max(lease_ends)), 1)
            club["years_left_first"] = round(years_between(as_of, min(lease_ends)), 1)
        else:
            club["lease_last"] = club["lease_first"] = None
            club["years_left"] = club["years_left_first"] = None
        club["closing_courses"] = [c for c in club["courses"] if "not renewed" in c.get("status", "")]
        club_events = [e for e in events if e.get("club_id") == club["id"]]
        club["has_data"] = bool(club_events)
        club["unclassified"] = [e for e in club_events if e["type"] == "ask" and not e.get("class_uid")]
        club["volume"] = [e for e in club_events if e["type"] == "transfer_volume"]

        classes = []
        for cls in club["classes"]:
            cls = dict(cls)
            cls["currency"] = club["currency"]
            evs = sorted([e for e in club_events if e.get("class_uid") == cls["uid"]], key=lambda e: e["posted"], reverse=True)
            asks = [e for e in evs if e["type"] == "ask"]
            live = [e for e in asks if (as_of - d(e["posted"])).days <= WINDOW_DAYS]
            latest_quote = {}
            for e in evs:  # newest first, so the first quote per broker is its current board price
                if e["type"] == "quote" and e["source_id"] not in latest_quote:
                    latest_quote[e["source_id"]] = e
            quotes = [{**q, "stale": (as_of - d(q["posted"])).days > QUOTE_DAYS} for q in latest_quote.values()]
            live_quotes = [q for q in quotes if not q["stale"]]
            live = live + live_quotes
            prices = [e["price"] for e in live]
            cls["listings"] = asks
            cls["quotes"] = sorted(quotes, key=lambda q: q["price"])
            cls["ask_count"] = len(live) - len(live_quotes)
            cls["quote_count"] = len(live_quotes)
            cls["history"] = sorted([e for e in evs if e["type"] in ("reported", "sale")], key=lambda e: e["posted"])
            sales = [e for e in evs if e["type"] == "sale"]
            cls["last_sale"] = sales[0] if sales else None
            cls["counted"] = len(live)
            if prices:
                cls["indicative"] = int(round(median(prices)))
                cls["low"], cls["high"] = min(prices), max(prices)
                cls["latest_posted"] = max(e["posted"] for e in live)
            else:
                cls["indicative"] = None
                last = (asks + [q for q in quotes])[0] if (asks or quotes) else None
                cls["last_seen"] = {"price": last["price"], "posted": last["posted"]} if last else None
            recent = [e for e in cls["history"] if (as_of - d(e["posted"])).days <= REFERENCE_DAYS]
            cls["reference"] = None if cls["indicative"] or not recent else max(recent, key=lambda e: e["posted"])
            if cls["indicative"] and club["years_left"] and club["years_left"] > 0:
                cls["per_year"] = int(round(cls["indicative"] / club["years_left"]))
            else:
                cls["per_year"] = None
            describe(cls)
            # change vs the most recent reported/sold price
            prior = cls["history"][-1] if cls["history"] else None
            if prior and cls["indicative"]:
                cls["vs_prior"] = {
                    "price": prior["price"], "posted": prior["posted"], "source_id": prior["source_id"], "type": prior["type"],
                    "pct": round((cls["indicative"] - prior["price"]) / prior["price"] * 100, 1),
                }
            else:
                cls["vs_prior"] = None
            classes.append(cls)
        club["classes"] = classes
        priced = [c for c in classes if c["indicative"]]
        club["headline"] = max(priced, key=lambda c: c["counted"] * 10 + (c["residency"] == "local")) if priced else None
        referenced = [c for c in classes if c["reference"]]
        # no live price: lead with the most recently reported class instead
        club["reference"] = None if priced or not referenced else max(referenced, key=lambda c: c["reference"]["posted"])
        club["listing_count"] = sum(c["counted"] for c in classes)
        club["ask_count"] = sum(c["ask_count"] for c in classes)
        club["sort_value"] = (club["headline"]["indicative"] if club["headline"]
                              else club["reference"]["reference"]["price"] if club["reference"] else 0)
        # outside Singapore a club gets its own page once anything is recorded for it
        club["has_page"] = club["country"] == "SG" or club["has_data"]
        clubs.append(club)

    clubs.sort(key=lambda c: (order.index(c["country"]) if c["country"] in order else 99, -c["sort_value"]))
    country_list = []
    for code in order:
        cc = [c for c in clubs if c["country"] == code]
        live_quotes = {q["source_id"] for c in cc for k in c["classes"] for q in k["quotes"] if not q["stale"]}
        country_list.append({**countries[code], "code": code, "club_ids": [c["id"] for c in cc],
                             "priced": sum(1 for c in cc if c["headline"]), "referenced": sum(1 for c in cc if c["reference"]),
                             "ask_count": sum(c["ask_count"] for c in cc), "broker_count": len(live_quotes),
                             "page_clubs": sum(1 for c in cc if c["has_page"])})
    all_hashes = [e["hash"] for e in events]
    from ledger import merkle_root
    return {
        "as_of": as_of.isoformat(),
        "window_days": WINDOW_DAYS,
        "clubs": clubs,
        "countries": country_list,
        "sources": sources,
        "listing_count": sum(c["listing_count"] for c in clubs),
        "ask_count": sum(c["ask_count"] for c in clubs),
        "broker_count": len({q["source_id"] for c in clubs for k in c["classes"] for q in k["quotes"] if not q["stale"]}),
        "quote_days": QUOTE_DAYS,
        "reference_days": REFERENCE_DAYS,
        "event_count": len(events),
        "chain_head": events[-1]["hash"] if events else None,
        "merkle_root": merkle_root(all_hashes),
    }
