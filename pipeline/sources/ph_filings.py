"""Philippine club share prices from the clubs' own annual reports to the SEC.

Golf clubs that sell proprietary shares in the Philippines are registered with
the Securities and Exchange Commission and file an annual report. Item 5 of that
report ("Market for Issuer's Common Equity") lists the high and low bid price of
a share in each quarter of the last three years, taken from newspaper
quotations. These are public regulatory filings, so reading them is fine.

Runs on the first Monday of each month:
1. Known filings in data/ph_filings.json are read once each.
2. For each tracked Philippine club, a web search looks for a newer filing.
   Filings found on the club's own site, the SEC or the stock exchange are
   recorded; filings found anywhere else are held for review.
Each quarter becomes one "reported" entry at the middle of its bid range, with
the range kept in the note.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from sources.firecrawl import scrape_json, search

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "data" / "ph_filings.json"
STATE = ROOT / "data" / "state_ph_filings.json"
OFFICIAL = ("sec.gov.ph", "edge.pse.com.ph", "pse.com.ph")
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}
MONTH_END = {1: 31, 2: 28, 3: 31, 4: 30, 5: 31, 6: 30, 7: 31, 8: 31, 9: 30, 10: 31, 11: 30, 12: 31}

SCHEMA = {
    "type": "object",
    "properties": {
        "club_name": {"type": "string"},
        "quarters": {"type": "array", "description": "The market value / high and low bid price table in Item 5",
                     "items": {"type": "object", "properties": {
                         "quarter_ended": {"type": "string", "description": "e.g. 'March 2025'"},
                         "high": {"type": "number"}, "low": {"type": "number"}},
                         "required": ["quarter_ended", "high", "low"]}},
    },
    "required": ["quarters"],
}
PROMPT = ("This is a Philippine golf club's annual report or information statement. Find the table of high and low bid prices "
          "of the club's shares by quarter (usually under 'Market for Issuer's Common Equity' or 'Market Value of Security'). "
          "Return every row exactly as printed, numbers in full pesos. Return an empty list if there is no such table.")


def quarter_end(text: str) -> str | None:
    m = re.search(r"([A-Za-z]+)\.?\s*,?\s*(\d{4})", text or "")
    if not m:
        return None
    month = next((v for k, v in MONTHS.items() if k.startswith(m.group(1).lower()[:3])), None)
    if not month:
        return None
    year = int(m.group(2))
    day = 29 if month == 2 and year % 4 == 0 else MONTH_END[month]
    return f"{year}-{month:02d}-{day:02d}"


def to_events(data: dict, club: dict, url: str, source_id: str, seen: date) -> list[dict]:
    uid = next((k["uid"] for k in club["classes"] if k.get("default")), club["classes"][0]["uid"])
    out = []
    for q in data.get("quarters") or []:
        when = quarter_end(q.get("quarter_ended"))
        try:
            hi, lo = float(q["high"]), float(q["low"])
        except (KeyError, TypeError, ValueError):
            continue
        if not when or when > seen.isoformat() or lo <= 0 or hi < lo or hi > 50 * lo:
            continue
        mid = int(round((hi + lo) / 2, -3))
        rng = f"₱{int(lo):,} to ₱{int(hi):,}" if hi != lo else f"₱{int(hi):,}"
        out.append({"type": "reported", "club_id": club["id"], "class_uid": uid, "price": mid, "currency": "PHP",
                    "posted": when, "observed": seen.isoformat(), "source_id": source_id, "source_url": url,
                    "detail": f"High and low bid {rng}, quarter ended {when[:7]}, from the club's annual report"})
    return out


def _official(url: str, club: dict) -> bool:
    host = urlparse(url).netloc.lower()
    site = urlparse(club.get("website") or "").netloc.lower().removeprefix("www.")
    return host.endswith(OFFICIAL) or (bool(site) and host.removeprefix("www.").endswith(site))


def fetch(seen: date, clubs: list[dict]) -> tuple[list[dict], list[dict], list[str]]:
    """clubs: the Philippine clubs in the register. Returns (record, hold, problems)."""
    cfg = json.loads(CONFIG.read_text()) if CONFIG.exists() else {"known": []}
    done = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    by_id = {c["id"]: c for c in clubs}
    accept, hold, problems = [], [], []
    todo = [(k["club_id"], k["url"], k.get("source_id", "ph-filings"), True) for k in cfg.get("known", [])]
    for c in clubs:
        if c.get("watch"):
            continue
        try:
            results = search(f'"{c["name"]}" annual report "market value" high low bid price', limit=3)
        except Exception as e:
            problems.append(f"Filing search {c['short']}: {e}")
            continue
        for r in results:
            url = r.get("url") or ""
            if url.lower().split("?")[0].endswith(".pdf"):
                todo.append((c["id"], url, "ph-filings", _official(url, c)))
    for club_id, url, source_id, official in todo:
        if url in done or club_id not in by_id:
            continue
        try:
            data = scrape_json(url, SCHEMA, PROMPT, purpose="filing")
        except Exception as e:
            problems.append(f"Filing {url}: {e}")
            continue
        evs = to_events(data, by_id[club_id], url, source_id, seen)
        (accept if official else hold).extend(evs)
        done.add(url)
    STATE.write_text(json.dumps(sorted(done), indent=1))
    return accept, hold, problems
