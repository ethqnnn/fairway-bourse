"""One-off: adds Tee Up Marketing's yearly price history (1990 to 2025) to the record.

Source: https://www.teeup-golf.com/cc/pricehistory/sin_golf.htm, read on 1 Dec 2026.
Tee Up's figures are local individual prices including the transfer fee. Each
year becomes one "reported" entry dated 1 July of that year. Years where the
broker shows two figures for different membership types (e.g. "24k/170k") are
skipped unless we know which figure is ours, so nothing is guessed. 2026 is
left out: this year is covered by the weekly readings.

Run once: python pipeline/backfill_teeup_history.py
Running it again adds nothing (entries are de-duplicated).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ledger import append, load, verify  # noqa: E402

URL = "https://www.teeup-golf.com/cc/pricehistory/sin_golf.htm"
OBSERVED = "2026-12-01"
FIRST_YEAR = 1990

# Values in thousands of SGD, 1990 to 2025, exactly as printed. None = no figure or ambiguous.
H = None
TABLE = {
    "FB-SG-CHANGI-FULL": ("changi", [44, 41, 42, 44, 40, 35, 26, 26, 15, 20, 18.5, 13, 12.8, 9.5, 7.5, 6, 7, 9.5, 6.5, 6.5,
                                     7, 5, 5, 5, 10, 5.5, 7, 8, 7.5, 6.5, 7.5, 9.5, 10.5, 8.8, 9, 7.5]),
    "FB-SG-KEPPEL-GOLF": ("keppel", [70, 79, 73, 72.5, 74, 65, 61, 59, 35, 43, 38, 30, 32, 25, 26, 22, 24.5, 43, 27, 28,
                                     26, 22, 19, 19, 15, 13, 13, 14, H, 13, 14, 19, 19.5, 13.5, 12, 10]),
    # Laguna sold a different, cheaper membership before 2017; from 2017 the second figure is the full membership.
    "FB-SG-LAGUNA-FULL": ("laguna", [H] * 27 + [170, 140, 135, 140, 165, 150, 150, 160, 150]),
    # Orchid shows two or three types in most years; only single-figure years from 2014 are used.
    "FB-SG-ORCHID-GOLD-L": ("orchid", [H] * 24 + [42, 29, 27] + [H] * 8 + [20]),
    "FB-SG-SICC-ORD-L": ("sicc", [H, H, H, 201, 199, 165, 163, 161, 130, 159, 150, 123, 140, 136, 131.5, 140, 165, 225, 150, 205,
                                  223, 205, 223, 224, 200, 190, 175, 195, 195, 190, 205, 295, 293, 370, 325, 350]),
    "FB-SG-SELETAR-ORD-L": ("seletar", [102, 102, 90, 106, 107, 89, 66, 62, 41, 58, 55, 43, 44.5, 42.5, 38, 37, 40, 62, 43, 45,
                                        43, 35, 37, 37, 48, 42, 41.5, 40, 46, 49, 50, 63, 64, 72, 69, 70]),
    "FB-SG-SENTOSA-ORD-L": ("sentosa", [250, 200, 250, 160, 170, 158, 138, 137, 80, 115, 120, 88, 87.5, 90, 113, 120, 168, 300, 160, 285,
                                        250, 230, 220, 218, 245, 210, 265, 282, 282, 270, 300, 430, 455, 555, 470, 520]),
    "FB-SG-TMCC-ORD-L": ("tmcc", [230, 240, 200, 184, 183, 168, 161, 160, 91, 143, 135, 110, 109, 95, 92, 90, 140, 185, 125, 160,
                                  168, 160, 142, 140, 130, 118, 90, 148, 153, 143, 153, 188, 190, 260, 215, 170]),
    "FB-SG-WARREN-GOLF": ("warren", [63, 58, 58, 58, 64, 62, 53, 59, 40, 54, 57, 42, 44.3, 38, 29, 25, 27, 43, 30, 38,
                                     37, 35, 30, 31, 30, 22, 21.5, 32, 29, 23, 24, 27.5, 30.5, 22.5, 22, 13]),
}


def events():
    out = []
    for uid, (club, values) in TABLE.items():
        assert len(values) == 36, (uid, len(values))
        for i, v in enumerate(values):
            if v is None:
                continue
            year = FIRST_YEAR + i
            out.append({
                "type": "reported", "club_id": club, "class_uid": uid, "price": int(round(v * 1000)), "currency": "SGD",
                "posted": f"{year}-07-01", "observed": OBSERVED, "source_id": "teeup-history", "source_url": URL,
                "includes_transfer_fee": True, "detail": f"Tee Up yearly price for {year}, local individual, transfer fee included",
            })
    return out


if __name__ == "__main__":
    added = append(events())
    assert verify(load())
    print(f"added {len(added)} yearly prices")
