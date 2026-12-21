"""The weekly job. Run by GitHub Actions every Monday morning (Singapore time).

1. Collect asking prices, broker board prices and transfer counts from each enabled source,
   in Singapore, Malaysia and the Philippines, and prices reported in the press across
   all six countries. On the first Monday of the month also read Philippine clubs' SEC filings.
2. Hold anything suspicious for review; append the rest to the hash-chained ledger.
3. Check club fee pages for changes.
4. Write data/weekly_report.md, a plain summary of what moved.
The site rebuilds from the updated data on deploy.
"""
from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledger import append, dedupe_key, load, verify  # noqa: E402
from market import build_market, money  # noqa: E402
from review import QUEUE, split  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT / "data" / "sources.json").read_text())


def main():
    today = date.today()
    monthly = today.day <= 7  # first Monday of the month
    market_now = build_market(today)
    before = {k["uid"]: k["indicative"] for c in market_now["clubs"] for k in c["classes"]}
    collected, problems, extra_hold = [], [], []

    from sources import carousell
    for mk, spec in carousell.MARKETS.items():
        if CONFIG.get(spec["config"], {}).get("enabled"):
            try:
                collected += carousell.fetch(today, mk)
            except Exception as e:
                problems.append(f"Carousell {mk.upper()}: {e}")
    if CONFIG.get("partner_feeds", {}).get("enabled"):
        from sources import partner_feeds
        got, issues = partner_feeds.fetch(today)
        collected += got
        problems += issues
    if CONFIG.get("news_watch", {}).get("enabled"):
        from sources import news_watch
        current = {c["id"]: (c["headline"]["indicative"] if c["headline"] else c["reference"]["reference"]["price"] if c["reference"] else None)
                   for c in market_now["clubs"]}
        got, held, issues = news_watch.fetch(today, {k: v for k, v in current.items() if v})
        collected += got
        extra_hold += held
        problems += issues
    if monthly and CONFIG.get("ph_filings", {}).get("enabled"):
        from sources import ph_filings
        got, held, issues = ph_filings.fetch(today, [c for c in market_now["clubs"] if c["country"] == "PH"])
        collected += got
        extra_hold += held
        problems += issues
    if CONFIG.get("brokers", {}).get("enabled"):
        from sources import brokers
        got, issues = brokers.fetch(today)
        collected += got
        problems += [f"Broker board {i}" for i in issues]
    if CONFIG.get("countryclub_ph", {}).get("enabled"):
        from sources import countryclub_ph
        try:
            got, issues = countryclub_ph.fetch(today)
            collected += got
            problems += issues
        except Exception as e:
            problems.append(f"countryclub.ph board: {e}")
    if CONFIG.get("sicc_transfers", {}).get("enabled"):
        from sources import sicc_transfers
        try:
            collected += sicc_transfers.fetch(today)
        except Exception as e:
            problems.append(f"SICC transfers: {e}")
    try:
        from fx import update as update_fx
        update_fx()
    except Exception as e:
        problems.append(f"Exchange rates (kept last week's): {e}")
    fee_changes = []
    if CONFIG.get("fee_watch", {}).get("enabled"):
        from sources import fee_watch
        try:
            fee_changes = fee_watch.check()
        except Exception as e:
            problems.append(f"Fee watch: {e}")

    unique = {}
    for e in collected:
        unique.setdefault(dedupe_key(e), e)
    collected = list(unique.values())
    accept, hold = split(collected, today)
    if extra_hold:
        with QUEUE.open("a") as f:
            for e in extra_hold:
                f.write(json.dumps({**e, "held_on": today.isoformat()}, ensure_ascii=False) + "\n")
        hold += extra_hold
    added = append(accept)
    assert verify(load()), "ledger hash chain is broken"
    after_market = build_market(today)
    moves = []
    for c in after_market["clubs"]:
        for k in c["classes"]:
            b, a = before.get(k["uid"]), k["indicative"]
            if a and b and a != b:
                moves.append(f"- {c['short']} {k['name'].lower()}: {money(b, c['currency'])} to {money(a, c['currency'])} ({(a - b) / b * 100:+.1f}%)")

    lines = [f"# Weekly run, {today.isoformat()}", "",
             f"New entries added to the record: {len(added)}. Held for review: {len(hold)}.", ""]
    lines += ["## Price moves", ""] + (moves or ["- No indicative price changed."]) + [""]
    if hold:
        lines += ["## Held for review", ""] + [f"- {e['club_id']} {e.get('class_uid')} ({e['type']}, {e['source_id']}): {money(e['price'], e.get('currency', 'SGD'))} posted {e['posted']} ({e.get('source_url')})" for e in hold] + [""]
    if fee_changes:
        lines += ["## Fee pages to check", ""] + [f"- {f['club_id']}: {f['issue']} ({f['url']})" for f in fee_changes] + [""]
    from sources import gate
    problems = [p for p in problems if not any(s in p for s in gate.SKIPPED)]  # skips are listed once, below
    if gate.SKIPPED:
        lines += ["## Skipped by the source check", "",
                  "These pages were not read, because data/source_register.json or the site's robots.txt (read today) did not allow it.", ""]
        lines += [f"- {s}" for s in gate.SKIPPED] + [""]
    if problems:
        lines += ["## Problems", ""] + [f"- {p}" for p in problems] + [""]
    lines += [f"Chain head: `{after_market['chain_head']}`", f"Combined fingerprint (Merkle root): `{after_market['merkle_root']}`"]
    (ROOT / "data" / "weekly_report.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
