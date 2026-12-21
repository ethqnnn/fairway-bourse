"""Weekly press check: finds membership and club share prices reported in the news.

Runs every Monday with the weekly job. For each country it searches the web,
reads the few most relevant articles, and pulls out any club price an article
states, with the date it applies to. Only the club, the price, the date, what
kind of price it is and the article link are kept.

A figure goes straight into the record only if the article is on a known news
site and the price is in a believable range for that club. Anything else is
held for review (data/review.jsonl), the same as a suspicious listing.
"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

from classify import club_currency, club_of, plausible_price
from sources import gate
from sources.firecrawl import scrape_json, search

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "data" / "state_news_seen.json"
PER_COUNTRY = 2  # new articles read per country per weekly run, to keep the scraping bill small

QUERIES = {
    "SG": ["Singapore golf club membership price"],
    "MY": ["Malaysia golf club membership resale price"],
    "PH": ["golf club share prices Philippines Leechiu", "Manila Golf Wack Wack share price"],
    "TH": ["Thailand golf club membership price resale"],
    "ID": ["harga membership golf Jakarta"],
    "VN": ["giá thẻ hội viên sân golf chuyển nhượng"],
}

TRUSTED = {
    "straitstimes.com", "businesstimes.com.sg", "channelnewsasia.com", "caproasia.com", "edgeprop.sg", "theedgesingapore.com",
    "theedgemalaysia.com", "thestar.com.my", "nst.com.my", "malaymail.com", "edgeprop.my", "freemalaysiatoday.com",
    "philstar.com", "inquirer.net", "insiderph.com", "mb.com.ph", "bworldonline.com", "rappler.com", "gmanetwork.com", "manilatimes.net",
    "bangkokpost.com", "nationthailand.com", "kontan.co.id", "kompas.com", "cnbcindonesia.com", "bisnis.com", "thejakartapost.com",
    "vnexpress.net", "cafef.vn", "tuoitre.vn", "thanhnien.vn", "vneconomy.vn", "theinvestor.vn",
}

SCHEMA = {
    "type": "object",
    "properties": {
        "article_date": {"type": "string", "description": "Publication date of the article, YYYY-MM-DD, empty if not shown"},
        "prices": {"type": "array", "items": {"type": "object", "properties": {
            "club": {"type": "string", "description": "Golf or country club name exactly as written"},
            "membership": {"type": "string", "description": "Membership or share type if stated, e.g. 'corporate share', 'family'"},
            "price": {"type": "number", "description": "The price as a plain number in full units (P190 million = 190000000)"},
            "currency": {"type": "string", "description": "ISO code: SGD, MYR, PHP, THB, IDR or VND"},
            "kind": {"type": "string", "enum": ["sold", "asking", "bid", "market", "club_price"],
                     "description": "sold = a completed sale; asking = a seller's price; bid = a buyer's offer; market = a going rate or index figure; club_price = what the club itself charges for a new membership"},
            "as_of": {"type": "string", "description": "Date the price applies to, YYYY-MM-DD, or the article date if not stated"},
        }, "required": ["club", "price", "currency", "kind"]}},
    },
    "required": ["prices"],
}
PROMPT = ("List every golf or country club membership or club share price this article states as a figure. "
          "Include only prices of memberships or shares, not green fees, monthly dues, property or land. "
          "Give each price in full units and say what kind of price it is. Do not guess figures that are not written.")

KIND_WORDS = {"sold": "Completed sale", "asking": "Seller's asking price", "bid": "Buyer's bid",
              "market": "Going rate", "club_price": "Club's own price for a new membership"}


def _domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def _trusted(url: str) -> bool:
    """A known news site whose terms allow automated reading (data/source_register.json says 'automatic')."""
    d = _domain(url)
    if not any(d == t or d.endswith("." + t) for t in TRUSTED):
        return False
    _, entry = gate.entry_for(d)
    return bool(entry) and entry.get("decision") == "automatic"


def _iso(s: str | None, fallback: str) -> str:
    if s and re.fullmatch(r"\d{4}-\d{2}-\d{2}", s.strip()):
        return s.strip()
    return fallback


def to_events(data: dict, url: str, country: str, seen: date, current: dict[str, int]) -> tuple[list[dict], list[dict]]:
    """current maps club_id to its present reference price, to spot figures that are out of line."""
    accept, hold = [], []
    article_date = _iso(data.get("article_date"), seen.isoformat())
    for p in data.get("prices") or []:
        name = (p.get("club") or "").strip()
        club = club_of(name, country) or next((club_of(name, c) for c in QUERIES if c != country and club_of(name, c)), None)
        if not club:
            continue
        cur = club_currency(club)
        if (p.get("currency") or "").upper() != cur or not plausible_price(p.get("price"), cur):
            continue
        from classify import class_of
        cls, note = class_of(club, f"{name} {p.get('membership') or ''}")
        posted = _iso(p.get("as_of"), article_date)
        if posted > seen.isoformat():
            posted = article_date
        e = {"type": "sale" if p.get("kind") == "sold" else "reported", "club_id": club, "class_uid": cls,
             "price": int(round(float(p["price"]))), "currency": cur, "posted": posted, "observed": seen.isoformat(),
             "source_id": "news-watch", "source_url": url,
             "detail": f"{KIND_WORDS.get(p.get('kind'), 'Reported price')}, reported by {_domain(url)}" + (f"; {note}" if note else "")}
        ref = current.get(club)
        sane = ref is None or 0.4 * ref <= e["price"] <= 2.5 * ref
        (accept if _trusted(url) and sane and cls and p.get("kind") != "club_price" else hold).append(e)
    return accept, hold


def fetch(seen: date, current: dict[str, int]) -> tuple[list[dict], list[dict], list[str]]:
    """Returns (events to record, events to hold for review, problems)."""
    done = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    accept, hold, problems = [], [], []
    for country, queries in QUERIES.items():
        read = 0
        for q in queries:
            if read >= PER_COUNTRY:
                break
            try:
                results = search(q, limit=6)
            except Exception as e:
                problems.append(f"News search '{q}': {e}")
                continue
            for r in results:
                url = (r.get("url") or "").split("#")[0]
                if not url or url in done or read >= PER_COUNTRY:
                    continue
                if not _trusted(url):
                    continue  # unknown sites, and sites whose terms forbid automated reading, are skipped
                try:
                    data = scrape_json(url, SCHEMA, PROMPT)
                except Exception as e:
                    problems.append(f"News article {url}: {e}")
                    continue
                a, h = to_events(data, url, country, seen, current)
                accept += a
                hold += h
                done.add(url)
                read += 1
    STATE.write_text(json.dumps(sorted(done), indent=1))
    return accept, hold, problems
