"""Monthly transfer counts from SICC's published General Committee decisions.

SICC posts a signed "Summary of Key Decisions" after each committee meeting,
listing how many membership transfers it approved. That is a real measure of
how many memberships change hands, which no listing site can give.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path

from sources.firecrawl import scrape_markdown, search

STATE = Path(__file__).resolve().parents[2] / "data" / "state_sicc_docs.json"
LOCAL = re.compile(r"(\d+)\s+Applications?\s+for\s+Transfer\s+of\s+Ordinary\s+\(Transferable\)\s+Membership\s+\(Local\s+to\s+Local\)", re.I)
MEETING = re.compile(r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),?\s+(\d{1,2}\s+\w+\s+\d{4})", re.I)


def parse(markdown: str) -> dict | None:
    m = LOCAL.search(markdown)
    d = MEETING.search(markdown)
    if not m or not d:
        return None
    try:
        meeting = datetime.strptime(d.group(1), "%d %B %Y").date()
    except ValueError:
        return None
    return {"count": int(m.group(1)), "meeting": meeting.isoformat()}


def fetch(seen: date) -> list[dict]:
    done = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    events = []
    for hit in search('site:sicc.org.sg "Summary of Key Decisions"', 15):
        url = hit.get("url", "")
        if not url.lower().endswith(".pdf") or url in done:
            continue
        parsed = parse(scrape_markdown(url, pdf=True))
        done.add(url)
        if parsed:
            events.append({"type": "transfer_volume", "club_id": "sicc", "posted": parsed["meeting"], "observed": seen.isoformat(),
                           "source_id": "sicc-gc", "source_url": url, "count": parsed["count"],
                           "detail": "Ordinary local-to-local transfers approved at one General Committee meeting"})
    STATE.write_text(json.dumps(sorted(done), indent=1))
    return events
