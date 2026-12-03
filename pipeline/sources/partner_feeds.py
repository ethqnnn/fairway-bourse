"""Price feeds from brokers and marketplaces that agree to share them.

This is the route for sources we may not scrape (ClubMarket, Mudah, most
broker sites): we ask, and if they say yes they give us a link to a CSV file
or a published Google Sheet that they keep up to date. Each Monday we read it.
Nothing is collected from a partner without their written agreement, and the
date and contact of that agreement are kept in data/partner_feeds.json.

The sheet needs these columns (header row, any order; extra columns ignored):
  club        Club name or our club id, e.g. "Saujana" or "saujana"
  membership  Membership type as they describe it, e.g. "Family golf"
  price       Number only, in the club's local currency unless currency is given
  kind        ask (a seller's price), quote (their current board price) or sold
  posted      Date the price was set or the sale completed, YYYY-MM-DD
  currency    Optional: SGD, MYR, PHP, THB, IDR or VND
  link        Optional: link to the listing on their site

To add a partner: add a source entry for them in data/registry.json (title,
url, publisher, kind "broker") and an entry in data/partner_feeds.json:
  {"id": "aneka", "name": "Aneka Clubs", "country": "MY",
   "url": "https://docs.google.com/spreadsheets/d/.../export?format=csv",
   "agreed": "2026-12-08, email from ...", "enabled": true}
"""
from __future__ import annotations

import csv
import io
import json
import re
import urllib.request
from datetime import date
from pathlib import Path

from classify import class_of, club_currency, club_of, plausible_price
from fx import convert

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "data" / "partner_feeds.json"
REGISTRY = ROOT / "data" / "registry.json"
KINDS = {"ask": "ask", "asking": "ask", "asking price": "ask", "quote": "quote", "board": "quote",
         "sold": "sale", "sale": "sale", "sold price": "sale", "last done": "sale"}

# Our own hand-check form: each row is credited to the site the advert was on.
HAND_SOURCES = [("carousell.", "hand-carousell"), ("mudah.my", "hand-mudah"), ("facebook.com", "hand-facebook"), ("fb.com", "hand-facebook")]


def hand_source(link: str) -> str:
    link = link.lower()
    return next((sid for dom, sid in HAND_SOURCES if dom in link), "hand-other")


def parse_date(text: str, fallback: str, seen: date) -> str | None:
    """YYYY-MM-DD, or a Google Forms date (day first, else month first). Blank means the day it was entered."""
    text = (text or "").strip()
    if not text:
        text = fallback
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return text
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if not m:
        return None
    a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    options = []
    for d, mo in ((a, b), (b, a)):
        try:
            options.append(date(y, mo, d))
        except ValueError:
            pass
    options = [o for o in options if o <= seen]
    return max(options).isoformat() if options else None


def club_by_name(name: str, names: dict[str, str]) -> str | None:
    key = re.sub(r"\s*\((sg|my|ph|th|id|vn)\)\s*$", "", name.strip().lower())
    return names.get(key)


def parse(text: str, feed: dict, seen: date, club_ids: set[str], names: dict[str, str] | None = None) -> tuple[list[dict], list[str]]:
    events, problems = [], []
    names = names or {}
    rows = csv.DictReader(io.StringIO(text))
    for i, row in enumerate(rows, 2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
        name = row.get("club", "")
        club = name.lower() if name.lower() in club_ids else club_by_name(name, names) or club_of(name, feed.get("country", "SG"))
        kind = KINDS.get((row.get("kind") or "ask").lower())
        stamp = parse_date((row.get("timestamp") or "").split(" ")[0], "", seen) or seen.isoformat()
        posted = parse_date(row.get("posted", ""), stamp, seen) or ""
        try:
            price = float(re.sub(r"[^\d.]", "", row.get("price", "")))
        except ValueError:
            price = None
        if not club or not kind or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", posted) or posted > seen.isoformat() or price is None:
            problems.append(f"{feed['name']} row {i}: skipped (club, kind, date or price not understood)")
            continue
        cur = club_currency(club)
        given = (row.get("currency") or cur).upper()
        if given != cur:
            price = convert(price, given, cur)
        if price is None or not plausible_price(price, cur):
            problems.append(f"{feed['name']} row {i}: price out of range")
            continue
        cls, note = class_of(club, f"{name} {row.get('membership', '')}")
        link = (row.get("link") or "").strip()
        if link and not re.fullmatch(r"https://[^\s<>\"']{4,500}", link):
            problems.append(f"{feed['name']} row {i}: link ignored (must start with https://)")
            link = ""
        sid = hand_source(link) if feed.get("hand") else feed["id"]
        listing = f"{sid}:{link}" if feed.get("hand") and link else f"{feed['id']}:{cls or club}:{'board' if kind == 'quote' else posted + ':' + str(int(price))}"
        e = {"type": kind, "club_id": club, "class_uid": cls, "price": int(round(price)), "currency": cur, "posted": posted,
             "observed": seen.isoformat(), "source_id": sid, "source_url": link or (None if feed.get("hand") else feed["url"]),
             "listing_id": listing,
             "includes_transfer_fee": None, "detail": note or (row.get("membership") or None)}
        events.append(e)
    return events, problems


def fetch(seen: date) -> tuple[list[dict], list[str]]:
    feeds = json.loads(CONFIG.read_text()).get("feeds", []) if CONFIG.exists() else []
    clubs = json.loads(REGISTRY.read_text())["clubs"]
    club_ids = {c["id"] for c in clubs}
    names = {c["name"].lower(): c["id"] for c in clubs}
    events, problems = [], []
    for feed in feeds:
        if not feed.get("enabled") or not feed.get("url"):
            continue
        try:
            req = urllib.request.Request(feed["url"], headers={"User-Agent": "FairwayBourse/1.0 (+https://www.fairwaybourse.com)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                text = r.read().decode("utf-8-sig")
        except Exception as e:
            problems.append(f"{feed['name']}: could not read the feed ({e})")
            continue
        got, issues = parse(text, feed, seen, club_ids, names)
        events += got
        problems += issues
    return events, problems
