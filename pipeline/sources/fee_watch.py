"""Watches the clubs' own fee pages and flags any change for review.

Fees are not updated automatically: a changed page goes to the review queue,
and a person (or Claude, in the weekly check) reads it and updates registry.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from sources.firecrawl import scrape_markdown

STATE = Path(__file__).resolve().parents[2] / "data" / "state_fee_pages.json"
PAGES = {
    "sentosa": "https://www.sentosagolf.com/membership/",
    "orchid": "https://www.orchidclub.com/membership",
    "tmcc": "https://www.tmcc.org.sg/membership",
    "keppel": "https://www.keppelclub.com.sg/?p=2909",
    "seletar": "https://www.seletarclub.org.sg/type-of-memberships/",
}


def check() -> list[dict]:
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    new, changes = {}, []
    for club, url in PAGES.items():
        try:
            text = scrape_markdown(url)
        except Exception as e:  # keep going; report the failure
            changes.append({"club_id": club, "url": url, "issue": f"could not fetch: {e}"})
            continue
        h = hashlib.sha256(" ".join(text.split()).encode()).hexdigest()
        new[club] = h
        if club in old and old[club] != h:
            changes.append({"club_id": club, "url": url, "issue": "fee page changed; check fees in registry.json"})
    STATE.write_text(json.dumps({**old, **new}, indent=1))
    return changes
