"""One-off seed of the event log from the launch research (26 Nov 2026).

Kept in the repo so the origin of every launch figure is reproducible.
Asking prices come from public Carousell listings seen on 26 Nov 2026; the
posted date is worked out from the listing's age ("3 days ago").
Only price, club, class, date and source are stored. No seller details.
"""
from datetime import date, timedelta

from ledger import EVENTS, append, load

OBSERVED = "2026-11-26"
TODAY = date(2026, 11, 26)


def ago(days=0, months=0, years=0):
    d = TODAY - timedelta(days=days)
    m = d.month - months
    y = d.year - years
    while m <= 0:
        m += 12
        y -= 1
    return date(y, m, min(d.day, 28)).isoformat()


def ask(club, cls, price, posted, detail=None):
    return {"type": "ask", "club_id": club, "class_uid": cls, "price": price, "currency": "SGD",
            "posted": posted, "observed": OBSERVED, "source_id": "carousell",
            "source_url": "https://www.carousell.sg/search/golf%20club%20membership",
            "includes_transfer_fee": None, "detail": detail}


def reported(club, cls, price, posted, source_id, detail):
    return {"type": "reported", "club_id": club, "class_uid": cls, "price": price, "currency": "SGD",
            "posted": posted, "observed": OBSERVED, "source_id": source_id, "detail": detail}


EVENTS_SEED = [
    # Prices reported in the press (history, not part of the current index)
    reported("sicc", "FB-SG-SICC-ORD-L", 295000, "2022-12-01", "caproasia-2025-07", "December 2022 record-high report quoted by Caproasia"),
    reported("sicc", "FB-SG-SICC-ORD-F", 490000, "2022-12-01", "caproasia-2025-07", "December 2022 record-high report quoted by Caproasia"),
    reported("sentosa", "FB-SG-SENTOSA-ORD-L", 500000, "2022-12-01", "caproasia-2025-07", "December 2022 record-high report quoted by Caproasia"),
    reported("sentosa", "FB-SG-SENTOSA-ORD-F", 830000, "2022-12-01", "caproasia-2025-07", "December 2022 record-high report quoted by Caproasia"),
    reported("tmcc", "FB-SG-TMCC-ORD-L", 195000, "2022-12-01", "caproasia-2025-07", "December 2022 record-high report quoted by Caproasia"),
    reported("sicc", "FB-SG-SICC-ORD-L", 345000, "2025-07-11", "caproasia-2025-07", "Reported 2025 price"),
    reported("sicc", "FB-SG-SICC-ORD-F", 500000, "2025-07-11", "caproasia-2025-07", "Reported 2025 price"),
    reported("sentosa", "FB-SG-SENTOSA-ORD-L", 500000, "2025-07-11", "caproasia-2025-07", "Reported 2025 price"),
    reported("sentosa", "FB-SG-SENTOSA-ORD-F", 700000, "2025-07-11", "caproasia-2025-07", "Reported 2025 price"),
    reported("tmcc", "FB-SG-TMCC-ORD-L", 208000, "2025-07-11", "caproasia-2025-07", "Reported 2025 price"),
    # Transfer volume published by the club itself
    {"type": "transfer_volume", "club_id": "sicc", "observed": OBSERVED, "posted": "2025-07-07",
     "source_id": "sicc-gc-2025-07", "count": 26,
     "detail": "Ordinary local-to-local transfers approved at one General Committee meeting (plus 1 foreign-to-foreign, 6 to children, 4 on death)"},
    # Asking prices, Carousell, seen 26 Nov 2026
    ask("sicc", "FB-SG-SICC-ORD-L", 358000, ago(days=1)),
    ask("sicc", "FB-SG-SICC-ORD-L", 350000, ago(days=4), "Advert covers local, foreign and corporate memberships; lowest price quoted"),
    ask("sicc", "FB-SG-SICC-ORD-L", 358888, ago(months=3)),
    ask("sentosa", "FB-SG-SENTOSA-ORD-F", 800000, ago(months=1)),
    ask("sentosa", "FB-SG-SENTOSA-ORD-L", 630000, ago(months=3), "Advert covers local and foreign, individual and corporate; lowest price quoted"),
    ask("tmcc", "FB-SG-TMCC-ORD-L", 155000, ago(months=3)),
    ask("tmcc", "FB-SG-TMCC-ORD-L", 155000, ago(months=10)),
    ask("seletar", "FB-SG-SELETAR-ORD-L", 77000, ago(days=10)),
    ask("seletar", "FB-SG-SELETAR-ORD-L", 81000, ago(days=12)),
    ask("seletar", "FB-SG-SELETAR-ORD-L", 80800, ago(days=24)),
    ask("seletar", "FB-SG-SELETAR-ORD-L", 79999, ago(days=30)),
    ask("laguna", "FB-SG-LAGUNA-FULL", 141888, ago(days=21), "Full membership, all days"),
    ask("laguna", "FB-SG-LAGUNA-FULL", 140000, ago(months=2), "Weekday and weekend"),
    ask("laguna", "FB-SG-LAGUNA-WKDY", 93000, ago(days=28), "Weekday, both courses, valid until Dec 2040"),
    ask("laguna", "FB-SG-LAGUNA-WKDY", 89000, ago(months=1), "Weekday Plus, both courses, family, local"),
    ask("laguna", None, 120000, ago(days=17), "Membership type not stated in the advert"),
    ask("warren", "FB-SG-WARREN-GOLF", 13500, ago(days=3)),
    ask("warren", "FB-SG-WARREN-GOLF", 15000, ago(days=4), "Full membership"),
    ask("warren", "FB-SG-WARREN-GOLF", 16000, ago(days=4)),
    ask("warren", "FB-SG-WARREN-GOLF", 12000, ago(months=2), "Family golf membership"),
    ask("warren", "FB-SG-WARREN-GOLF", 10000, ago(months=3)),
    ask("warren", None, 7500, ago(months=2), "Ladies membership"),
    ask("warren", "FB-SG-WARREN-GOLF", 16500, ago(years=1)),
    ask("warren", "FB-SG-WARREN-SOC", 3188, ago(days=8)),
    ask("warren", "FB-SG-WARREN-SOC", 800, ago(months=4)),
    ask("orchid", "FB-SG-ORCHID-GOLD-L", 17500, ago(months=3), "Membership type not stated; price is consistent with a golfing membership"),
    ask("changi", "FB-SG-CHANGI-FULL", 6500, ago(days=20)),
    ask("changi", "FB-SG-CHANGI-FULL", 7000, ago(days=22)),
    ask("changi", "FB-SG-CHANGI-FULL", 7200, ago(months=3)),
    ask("changi", "FB-SG-CHANGI-FULL", 7500, ago(months=3)),
    ask("changi", "FB-SG-CHANGI-FULL", 8500, ago(months=3)),
    ask("changi", "FB-SG-CHANGI-FULL", 7800, ago(months=4)),
    ask("keppel", "FB-SG-KEPPEL-GOLF", 9000, ago(months=10)),
    ask("keppel", "FB-SG-KEPPEL-GOLF", 11000, ago(years=1)),
]

# Hand-entered launch listings had no advert links, so the weekly run (which records each
# advert's own link and ID) would double-count them. The live run now supplies all asks.
EVENTS_SEED = [e for e in EVENTS_SEED if e["type"] != "ask"]

if __name__ == "__main__":
    if load():
        raise SystemExit(f"{EVENTS} already has events; seed runs once.")
    added = append(EVENTS_SEED)
    print(f"seeded {len(added)} events")
