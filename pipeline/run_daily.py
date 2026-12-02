"""The daily job. Run by GitHub Actions every morning (Singapore time).

Reads only the hand-check form and any partner price feeds (no Firecrawl, no scraping), holds
anything suspicious for review, and appends the rest to the ledger. The site rebuilds on deploy,
so a price entered on the form one day is on the site the next morning.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledger import append, dedupe_key, load, verify  # noqa: E402
from market import money  # noqa: E402
from review import QUEUE, split  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "data" / "sources.json").read_text())


def main():
    today = date.today()
    if not CONFIG.get("partner_feeds", {}).get("enabled"):
        print("Partner feeds are switched off in data/sources.json.")
        return
    from sources import partner_feeds
    collected, problems = partner_feeds.fetch(today)
    unique = {}
    for e in collected:
        unique.setdefault(dedupe_key(e), e)
    accept, hold = split(list(unique.values()), today)
    added = append(accept)
    assert verify(load()), "ledger hash chain is broken"
    lines = [f"Daily run {today.isoformat()}: {len(added)} new entries, {len(hold)} held for review."]
    lines += [f"- added {e['club_id']} {money(e['price'], e['currency'])} ({e['type']}, {e['source_id']})" for e in added]
    lines += [f"- held {e['club_id']} {money(e['price'], e['currency'])} ({e['type']}, {e['source_id']}), see {QUEUE.name}" for e in hold]
    lines += [f"- problem: {p}" for p in problems]
    print("\n".join(lines))
    (ROOT / "data" / "daily_report.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
