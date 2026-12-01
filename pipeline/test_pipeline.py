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
# broker boards: rows map to the right class, untracked types are skipped, one price per class per board
from sources.brokers import to_events as board_events, class_for
rows = {"page_updated": "2026-11-28", "rows": [
    {"club": "SICC", "membership": "Local Individual", "price_sgd": 350000, "price_kind": "last_sale"},
    {"club": "SICC", "membership": "Local Individual", "price_sgd": 356000, "price_kind": "asking"},
    {"club": "SICC", "membership": "Local Corporate", "price_sgd": 450000, "price_kind": "last_sale"},
    {"club": "Orchid CC", "membership": "Local Individual", "price_sgd": 22000, "price_kind": "last_sale"},
    {"club": "Changi CC", "membership": "Local Individual", "price_sgd": 9500, "price_kind": "last_sale"},
    {"club": "Horizon Hills", "membership": "", "price_sgd": 15000, "price_kind": "last_sale"}]}
b = [(e["type"], e["class_uid"], e["price"]) for e in board_events("singolf", rows, SEEN)]
assert b == [("sale", "FB-SG-SICC-ORD-L", 350000), ("quote", "FB-SG-SICC-ORD-L", 356000),
             ("sale", "FB-SG-ORCHID-GOLD-L", 22000), ("sale", "FB-SG-CHANGI-FULL", 9500)], b
assert class_for("laguna", "Full Individual (Local)") == "FB-SG-LAGUNA-FULL"
assert class_for("laguna", "Full Corporate (Local), 1 Nominee") is None
assert class_for("sentosa", "Local Corporate with 2 Nominees") == "FB-SG-SENTOSA-CORP-L"
assert class_for("orchid", "Silver Golfing") is None and class_for("warren", "Social") == "FB-SG-WARREN-SOC"
q1 = board_events("teeup", {"page_updated": "2026-12-01", "rows": [{"club": "Keppel Club", "membership": "", "price_sgd": 9000, "price_kind": "indicative"}]}, SEEN)[0]
q2 = dict(q1, posted="2026-12-08")
assert ledger.dedupe_key(q1) != ledger.dedupe_key(q2)  # same price on a newer board date is a new reading
assert ledger.verify(ledger.load())
print(f"all checks passed: {len(ev)} listings classified, 2 ignored (Malaysian club, S$1 placeholder)")
