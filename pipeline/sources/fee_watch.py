"""Watches the clubs' own fee pages and flags any change for review.

Pages are only fingerprinted, never stored or republished ("watch_only" in
data/source_register.json). Fees are not updated automatically: a changed page goes to the review queue,
and a person (or Claude, in the weekly check) reads it and updates registry.json.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from sources.firecrawl import scrape_markdown

STATE = Path(__file__).resolve().parents[2] / "data" / "state_fee_pages.json"
PAGES = {
    "sentosa": "https://www.sentosagolf.com/membership/",
    "orchid": "https://www.orchidclub.com/membership",
    "tmcc": "https://www.tmcc.org.sg/membership",
    "seletar": "https://www.seletarclub.org.sg/type-of-memberships/",
    # Keppel Club is not watched: its site sits behind a bot check (see data/source_register.json). Check by hand.
}


def check() -> list[dict]:
    old = json.loads(STATE.read_text()) if STATE.exists() else {}
    new, changes = {}, []
    for club, url in PAGES.items():
        try:
            text = scrape_markdown(url, purpose="watch")
        except Exception as e:  # keep going; report the failure
            changes.append({"club_id": club, "url": url, "issue": f"could not fetch: {e}"})
            continue
        # fingerprint only the lines with money in them, so live bits of a page (weather, haze readings, news) don't raise a false alarm
        money = [" ".join(line.split()) for line in text.splitlines() if re.search(r"(S?\$|SGD)\s?\d", line)]
        h = hashlib.sha256("\n".join(money).encode()).hexdigest()
        new[club] = h
        if club in old and old[club] != h:
            changes.append({"club_id": club, "url": url, "issue": "fee page changed; check fees in registry.json"})
    STATE.write_text(json.dumps({**old, **new}, indent=1))
    return changes
