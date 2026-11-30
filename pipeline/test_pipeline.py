"""Run: python pipeline/test_pipeline.py"""
import json, sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from classify import club_of, class_of, posted_from_age
from sources.carousell import to_events
from sources.sicc_transfers import parse
import ledger

SEEN = date(2026, 11, 26)
raw = json.loads((Path(__file__).parent / "fixtures/carousell_2026-11-26.json").read_text())["listings"]
ev = to_events(raw, SEEN, "x")
got = [(e["club_id"], e["class_uid"], e["price"], e["posted"]) for e in ev]
expect = [
 ("sicc", "FB-SG-SICC-ORD-L", 358000, "2026-11-25"), ("warren", "FB-SG-WARREN-GOLF", 13500, "2026-11-23"),
 ("warren", "FB-SG-WARREN-GOLF", 15000, "2026-11-22"), ("seletar", "FB-SG-SELETAR-ORD-L", 77000, "2026-11-16"),
 ("warren", "FB-SG-WARREN-SOC", 3188, "2026-11-18"), ("changi", "FB-SG-CHANGI-FULL", 7200, "2026-08-28"),
 ("laguna", "FB-SG-LAGUNA-FULL", 141888, "2026-11-05"), ("sentosa", "FB-SG-SENTOSA-ORD-F", 800000, "2026-10-27"),
 ("laguna", "FB-SG-LAGUNA-WKDY", 93000, "2026-10-29"), ("warren", None, 7500, "2026-09-27"),
 ("sicc", "FB-SG-SICC-ORD-L", 350000, "2026-11-22"), ("tmcc", "FB-SG-TMCC-ORD-L", 155000, "2026-08-28"),
 ("laguna", None, 120000, "2026-11-09"), ("orchid", None, 2000, "2026-11-26"),
]
assert got == expect, "\n".join(map(str, got))
# same listing next week keeps its posted date
mem = {}
a = to_events(raw[:1], SEEN, "x", mem); b = to_events([{**raw[0], "posted_ago": "8 days ago"}], date(2026, 12, 3), "x", mem)
assert a[0]["posted"] == b[0]["posted"]
md = "Monday, 7 July 2025 ... (iv) 26 Applications for Transfer of Ordinary (Transferable) Membership (Local to Local) at a Transfer Fee of $50,000"
assert parse(md) == {"count": 26, "meeting": "2025-07-07"}
u1 = "https://www.carousell.sg/p/warren-golf-country-club-social-membership-1474723948/?t-id=AAA&t-tap_index=12"
u2 = "https://www.carousell.sg/p/warren-golf-country-club-social-membership-1474723948/?t-id=BBB&t-tap_index=2"
dup = to_events([{"title": "Warren Golf & Country Club Social Membership", "price_sgd": 3188, "posted_ago": "8 days ago", "url": u1},
                 {"title": "Warren Golf & Country Club Social Membership", "price_sgd": 3188, "posted_ago": "8 days ago", "url": u2}], SEEN, "x", {})
assert dup[0]["listing_id"] == "1474723948" and "?" not in dup[0]["source_url"]
assert ledger.dedupe_key(dup[0]) == ledger.dedupe_key(dup[1])
assert ledger.verify(ledger.load())
print(f"all checks passed: {len(ev)} listings classified, 2 ignored (Malaysian club, S$1 placeholder)")
