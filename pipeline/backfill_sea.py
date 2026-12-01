"""One-off: records published Malaysian and Philippine prices found while adding those countries.

Every entry names its source (data/registry.json) and keeps the article's own
wording of what the figure is. Safe to run twice: the ledger skips duplicates.

Philippine figures are per share, in pesos. Malaysian figures are asking prices
in ringgit from public adverts, recorded by hand (Mudah.my does not allow
automated collection, so it is never scraped).
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledger import append, load, verify  # noqa: E402

TODAY = date.today().isoformat()


def ev(kind, club, uid, price, cur, posted, source, detail, url=None, listing_id=None):
    e = {"type": kind, "club_id": club, "class_uid": uid, "price": int(price), "currency": cur, "posted": posted,
         "observed": TODAY, "source_id": source, "detail": detail}
    if url:
        e["source_url"] = url
    if listing_id:
        e["listing_id"] = listing_id
        e["includes_transfer_fee"] = None
    return e


P = "PHP"
PH = [
    # Leechiu Property Consultants via InsiderPH, second quarter 2025
    ev("reported", "manilagolf", "FB-PH-MGCC-SHARE", 195_000_000, P, "2025-03-31", "leechiu-2025-q2", "Leechiu share price, first quarter 2025"),
    ev("reported", "manilagolf", "FB-PH-MGCC-SHARE", 193_000_000, P, "2025-06-30", "leechiu-2025-q2", "Leechiu share price, second quarter 2025"),
    ev("reported", "wackwack", "FB-PH-WACK-SHARE", 89_000_000, P, "2025-06-30", "leechiu-2025-q2", "Leechiu share price, second quarter 2025"),
    ev("reported", "staelena", "FB-PH-STAELENA-A", 25_000_000, P, "2025-06-30", "leechiu-2025-q2", "Leechiu share price, second quarter 2025"),
    ev("reported", "alabang", "FB-PH-ACC-SHARE", 19_000_000, P, "2025-06-30", "leechiu-2025-q2", "Leechiu share price, second quarter 2025"),
    ev("reported", "baguiocc", "FB-PH-BAGUIO-SHARE", 6_250_000, P, "2025-06-30", "leechiu-2025-q2", "Leechiu share price, second quarter 2025"),
    ev("reported", "southwoods", "FB-PH-SOUTHWOODS-SHARE", 6_000_000, P, "2025-06-30", "leechiu-2025-q2", "Leechiu share price, second quarter 2025"),
    # Leechiu data via Inquirer, December 2021
    ev("reported", "manilagolf", "FB-PH-MGCC-SHARE", 83_000_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "wackwack", "FB-PH-WACK-SHARE", 45_000_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "alabang", "FB-PH-ACC-SHARE", 7_000_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "southwoods", "FB-PH-SOUTHWOODS-SHARE", 1_900_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "midlands", "FB-PH-TMGC-SHARE", 1_000_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "malarayat", "FB-PH-MALARAYAT-SHARE", 500_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "anvaya", "FB-PH-ANVAYA-SHARE", 1_250_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "baguiocc", "FB-PH-BAGUIO-SHARE", 4_000_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    ev("reported", "valleygolf", "FB-PH-VALLEY-SHARE", 1_500_000, P, "2021-12-01", "leechiu-2021-12", "Leechiu share value, December 2021"),
    # GG&A Club Shares figures quoted by The Philippine Star, May 2026 (seller listings as of 11 May 2026)
    ev("reported", "canlubang", "FB-PH-CANLUBANG-SHARE", 8_400_000, P, "2026-05-11", "philstar-2026-05", "Sellers' listed price per GG&A Club Shares"),
    ev("reported", "orchardph", "FB-PH-ORCHARD-SHARE", 4_500_000, P, "2026-05-11", "philstar-2026-05", "Sellers' listed price per GG&A Club Shares"),
    ev("reported", "riviera", "FB-PH-RIVIERA-SHARE", 1_700_000, P, "2026-05-11", "philstar-2026-05", "Sellers' listed price per GG&A Club Shares"),
    ev("reported", "wackwack", "FB-PH-WACK-SHARE", 90_000_000, P, "2026-05-11", "philstar-2026-05", "Going price per GG&A Club Shares"),
    ev("reported", "valleygolf", "FB-PH-VALLEY-SHARE", 4_500_000, P, "2026-05-11", "philstar-2026-05", "Reported selling price, \"as much as\""),
    ev("reported", "manilagolf", "FB-PH-MGCC-SHARE", 202_500_000, P, "2026-05-16", "philstar-2026-05", "Reported range ₱190,000,000 to ₱215,000,000; middle shown"),
    ev("reported", "midlands", "FB-PH-TMGC-SHARE", 3_000_000, P, "2026-05-11", "philstar-2026-05", "Reported market price \"up to\""),
    # The same article's 2020 comparison figures (GG&A seller listings in 2020)
    ev("reported", "canlubang", "FB-PH-CANLUBANG-SHARE", 1_500_000, P, "2020-07-01", "philstar-2026-05", "2020 seller listing per GG&A Club Shares"),
    ev("reported", "orchardph", "FB-PH-ORCHARD-SHARE", 500_000, P, "2020-07-01", "philstar-2026-05", "2020 seller listing per GG&A Club Shares"),
    ev("reported", "wackwack", "FB-PH-WACK-SHARE", 43_000_000, P, "2020-07-01", "philstar-2026-05", "2020 seller listing per GG&A Club Shares"),
    ev("reported", "valleygolf", "FB-PH-VALLEY-SHARE", 1_400_000, P, "2020-07-01", "philstar-2026-05", "2020 seller listing per GG&A Club Shares"),
    ev("reported", "manilagolf", "FB-PH-MGCC-SHARE", 75_000_000, P, "2020-07-01", "philstar-2026-05", "2020 seller listing per GG&A Club Shares (corporate share)"),
    # December 2018 bids and asks (The Philippine Star)
    ev("reported", "manilagolf", "FB-PH-MGCC-SHARE", 62_500_000, P, "2018-12-21", "philstar-2018-12", "GG&A buy offers ₱60,000,000 (individual) and ₱65,000,000 (corporate), no seller; middle shown"),
    ev("reported", "wackwack", "FB-PH-WACK-SHARE", 37_000_000, P, "2018-12-21", "philstar-2018-12", "G&W bid ₱35,000,000 against ₱39,000,000 asking; middle shown"),
    # Pueblo de Oro sells shares itself
    ev("reported", "pueblodeoro", "FB-PH-PDO-A", 530_000, P, TODAY, "pueblodeoro-club", "The club's own price for a new Class A share, payable over two years"),
]

# Tagaytay Highlands and Midlands annual reports: quarterly high and low bids (newspaper quotations)
THIGC = [("2023-03-31", 2_000_000, 1_500_000), ("2023-06-30", 2_000_000, 1_900_000), ("2023-09-30", 2_200_000, 1_900_000),
         ("2023-12-31", 2_000_000, 1_900_000), ("2024-03-31", 3_000_000, 2_000_000), ("2024-06-30", 3_000_000, 3_000_000),
         ("2024-09-30", 3_000_000, 3_000_000), ("2024-12-31", 3_000_000, 3_000_000), ("2025-03-31", 3_000_000, 3_000_000),
         ("2025-06-30", 3_000_000, 3_000_000), ("2025-09-30", 3_000_000, 2_600_000), ("2025-12-31", 2_700_000, 2_700_000)]
TMGC = [("2023-03-31", 1_500_000, 1_500_000), ("2023-06-30", 1_850_000, 1_500_000), ("2023-09-30", 1_850_000, 1_850_000),
        ("2023-12-31", 1_850_000, 1_850_000), ("2024-03-31", 3_000_000, 3_000_000), ("2024-06-30", 3_000_000, 3_000_000),
        ("2024-09-30", 3_000_000, 3_000_000), ("2024-12-31", 2_800_000, 2_800_000), ("2025-03-31", 2_800_000, 2_800_000),
        ("2025-06-30", 2_500_000, 2_500_000), ("2025-09-30", 2_500_000, 2_500_000), ("2025-12-31", 2_500_000, 2_500_000)]


def filing(club, uid, rows, source):
    out = []
    for when, hi, lo in rows:
        rng = f"₱{lo:,} to ₱{hi:,}" if hi != lo else f"₱{hi:,}"
        out.append(ev("reported", club, uid, round((hi + lo) / 2, -3), P, when, source,
                      f"High and low bid {rng}, quarter ended {when[:7]}, from the club's annual report"))
    return out


M = "MYR"
MY = [
    ev("ask", "saujana", "FB-MY-SAUJANA-FAM", 30_000, M, "2026-07-04", "mudah-hand", "Family golf membership; buyer pays the club's transfer fee",
       "https://www.mudah.my/for-sale-saujana-golf-country-club-family-golf-115173239.htm", "mudah:115173239"),
    ev("ask", "tropicana", "FB-MY-TROPICANA-SGL", 23_000, M, "2026-06-27", "mudah-hand", "Single golf and sports membership, excluding transfer fees",
       "https://www.mudah.my/tropicana-golf-club-single-golf-sports-member-115115961.htm", "mudah:115115961"),
    ev("ask", "tropicana", "FB-MY-TROPICANA-SGL", 25_360, M, "2026-07-14", "mudah-hand", "Single membership, advertised by Aneka Clubs",
       "https://www.mudah.my/anekaclubs", "mudah:aneka:tropicana-single:2026-07-14"),
    ev("ask", "tropicana", "FB-MY-TROPICANA-FAM", 15_400, M, "2026-07-14", "mudah-hand", "Family membership, advertised by Aneka Clubs",
       "https://www.mudah.my/anekaclubs", "mudah:aneka:tropicana-family:2026-07-14"),
    ev("ask", "glenmarie", "FB-MY-GLENMARIE-GOLF", 33_200, M, "2026-07-14", "mudah-hand", "Golf membership, advertised by Aneka Clubs",
       "https://www.mudah.my/anekaclubs", "mudah:aneka:glenmarie:2026-07-14"),
]


def main():
    events = PH + filing("tagaytayhighlands", "FB-PH-THIGC-SHARE", THIGC, "thigc-17a-2025") + filing("midlands", "FB-PH-TMGC-SHARE", TMGC, "tmgc-17a-2025") + MY
    added = append(events)
    assert verify(load()), "ledger hash chain is broken"
    print(f"added {len(added)} of {len(events)} entries")


if __name__ == "__main__":
    main()
