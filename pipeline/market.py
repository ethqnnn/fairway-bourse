"""Turns the register and the event log into the published market view.

Method (also shown on the methodology page):
- The indicative price of a class is the median of asking prices posted in
  the last WINDOW_DAYS days. Older listings stay visible but do not count.
- Range is the lowest and highest counted asking price.
- Reported prices (press) and sold prices are shown as history. Once sold
  prices are reported to us, they will lead the index.
- Price per lease year = indicative price / years left on the club's
  longest-running course lease.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from statistics import median

from ledger import load as load_events

ROOT = Path(__file__).resolve().parent.parent
WINDOW_DAYS = 180


def d(s: str) -> date:
    return date.fromisoformat(s)


def years_between(a: date, b: date) -> float:
    return (b - a).days / 365.25


def build_market(as_of: date) -> dict:
    registry = json.loads((ROOT / "data" / "registry.json").read_text())
    events = load_events()
    sources = registry["sources"]

    clubs = []
    for club in registry["clubs"]:
        club = dict(club)
        lease_ends = [d(c["lease_end"]) for c in club["courses"]]
        club["lease_last"] = max(lease_ends).isoformat()
        club["lease_first"] = min(lease_ends).isoformat()
        club["years_left"] = round(years_between(as_of, max(lease_ends)), 1)
        club["years_left_first"] = round(years_between(as_of, min(lease_ends)), 1)
        club["closing_courses"] = [c for c in club["courses"] if "not renewed" in c["status"]]
        club_events = [e for e in events if e.get("club_id") == club["id"]]
        club["unclassified"] = [e for e in club_events if e["type"] == "ask" and not e.get("class_uid")]
        club["volume"] = [e for e in club_events if e["type"] == "transfer_volume"]

        classes = []
        for cls in club["classes"]:
            cls = dict(cls)
            evs = sorted([e for e in club_events if e.get("class_uid") == cls["uid"]], key=lambda e: e["posted"], reverse=True)
            asks = [e for e in evs if e["type"] == "ask"]
            live = [e for e in asks if (as_of - d(e["posted"])).days <= WINDOW_DAYS]
            prices = [e["price"] for e in live]
            cls["listings"] = asks
            cls["history"] = sorted([e for e in evs if e["type"] in ("reported", "sale")], key=lambda e: e["posted"])
            cls["counted"] = len(live)
            if prices:
                cls["indicative"] = int(round(median(prices)))
                cls["low"], cls["high"] = min(prices), max(prices)
                cls["latest_posted"] = max(e["posted"] for e in live)
            else:
                cls["indicative"] = None
                last = asks[0] if asks else None
                cls["last_seen"] = {"price": last["price"], "posted": last["posted"]} if last else None
            if cls["indicative"] and club["years_left"] > 0:
                cls["per_year"] = int(round(cls["indicative"] / club["years_left"]))
            else:
                cls["per_year"] = None
            # change vs the most recent reported/sold price
            prior = cls["history"][-1] if cls["history"] else None
            if prior and cls["indicative"]:
                cls["vs_prior"] = {
                    "price": prior["price"], "posted": prior["posted"], "source_id": prior["source_id"],
                    "pct": round((cls["indicative"] - prior["price"]) / prior["price"] * 100, 1),
                }
            else:
                cls["vs_prior"] = None
            classes.append(cls)
        club["classes"] = classes
        priced = [c for c in classes if c["indicative"]]
        club["headline"] = max(priced, key=lambda c: c["counted"] * 10 + (c["residency"] == "local")) if priced else None
        club["listing_count"] = sum(c["counted"] for c in classes)
        clubs.append(club)

    clubs.sort(key=lambda c: -(c["headline"]["indicative"] if c["headline"] else 0))
    all_hashes = [e["hash"] for e in events]
    from ledger import merkle_root
    return {
        "as_of": as_of.isoformat(),
        "window_days": WINDOW_DAYS,
        "clubs": clubs,
        "sources": sources,
        "listing_count": sum(c["listing_count"] for c in clubs),
        "event_count": len(events),
        "chain_head": events[-1]["hash"] if events else None,
        "merkle_root": merkle_root(all_hashes),
    }
