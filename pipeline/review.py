"""Holds back suspicious figures before they reach the public record.

A new asking price is held for review if it would move its class's indicative
price by more than 20% in one week, or sits outside 0.6x to 1.5x the
current median. Held items go to data/review.jsonl; approve them by moving
them into the ledger with `python pipeline/approve.py`.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from statistics import median

from ledger import load

ROOT = Path(__file__).resolve().parent.parent
QUEUE = ROOT / "data" / "review.jsonl"
WINDOW = 180
MAX_MOVE = 0.20


def _live_prices(events, cls, as_of):
    return [e["price"] for e in events if e.get("class_uid") == cls and e["type"] == "ask"
            and (as_of - date.fromisoformat(e["posted"])).days <= WINDOW]


def split(new_events: list[dict], as_of: date) -> tuple[list[dict], list[dict]]:
    existing = load()
    accept, hold = [], []
    by_class: dict[str, list[dict]] = {}
    for e in new_events:
        if e["type"] not in ("ask", "quote") or not e.get("class_uid"):
            accept.append(e)
            continue
        by_class.setdefault(e["class_uid"], []).append(e)
    for cls, evs in by_class.items():
        before = _live_prices(existing, cls, as_of)
        if not before:
            accept.extend(evs)  # first data for this class: publish, the weekly check looks at it
            continue
        m0 = median(before)
        fresh = [e for e in evs if (as_of - date.fromisoformat(e["posted"])).days <= WINDOW]
        m1 = median(before + [e["price"] for e in fresh]) if fresh else m0
        moved = len(before) >= 3 and abs(m1 - m0) / m0 > MAX_MOVE
        for e in evs:
            outlier = len(before) >= 3 and not (0.6 * m0 <= e["price"] <= 1.5 * m0)
            (hold if moved or outlier else accept).append(e)
    if hold:
        with QUEUE.open("a") as f:
            for e in hold:
                f.write(json.dumps({**e, "held_on": as_of.isoformat()}, ensure_ascii=False) + "\n")
    return accept, hold
