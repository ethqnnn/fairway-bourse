"""One-off: adds the Southeast Asian countries, clubs and sources to data/registry.json.

Safe to run twice: it only adds what is missing. Kept in the repo so the
register's history is reproducible.

Countries are tiered by how much of their market is public:
- deep: Singapore. Listings, broker boards, long history.
- active: Malaysia and the Philippines. Real resale markets with public prices.
- thin: Thailand, Indonesia and Vietnam. Memberships are mostly sold by the
  clubs themselves; resale prices are rarely published. Clubs are "watched"
  and get a page as soon as a price is recorded.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REG = ROOT / "data" / "registry.json"

COUNTRIES = {
    "SG": {"name": "Singapore", "slug": "singapore", "currency": "SGD", "tier": "deep"},
    "MY": {"name": "Malaysia", "slug": "malaysia", "currency": "MYR", "tier": "active"},
    "PH": {"name": "Philippines", "slug": "philippines", "currency": "PHP", "tier": "active"},
    "TH": {"name": "Thailand", "slug": "thailand", "currency": "THB", "tier": "thin"},
    "ID": {"name": "Indonesia", "slug": "indonesia", "currency": "IDR", "tier": "thin"},
    "VN": {"name": "Vietnam", "slug": "vietnam", "currency": "VND", "tier": "thin"},
}

SG_CITY = "Singapore"

SOURCES = {
    "carousell-my": {"title": "Carousell Malaysia: public membership listings", "url": "https://www.carousell.com.my/search/golf%20membership",
                     "published": None, "publisher": "Carousell Malaysia", "kind": "listing"},
    "carousell-ph": {"title": "Carousell Philippines: public club share listings", "url": "https://www.carousell.ph/search/golf%20share",
                     "published": None, "publisher": "Carousell Philippines", "kind": "listing"},
    "mudah-hand": {"title": "Mudah.my: public membership adverts, recorded by hand (Mudah does not allow automated collection)",
                   "url": "https://www.mudah.my/", "published": None, "publisher": "Mudah.my advert", "kind": "listing"},
    "news-watch": {"title": "Prices reported in the press, found by our monthly news check", "url": "https://www.fairwaybourse.com/method/",
                   "published": None, "publisher": "Press report", "kind": "press"},
    "ph-filings": {"title": "Philippine clubs' annual reports to the SEC: high and low bid prices each quarter",
                   "url": "https://www.sec.gov.ph/", "published": None, "publisher": "Club annual report (SEC)", "kind": "filing"},
    "partner-feed": {"title": "Price feeds sent to us by brokers and marketplaces that agreed to share them",
                     "url": "https://www.fairwaybourse.com/brokers/", "published": None, "publisher": "Partner feed", "kind": "broker"},
    "leechiu-2025-q2": {"title": "InsiderPH: Leechiu Property Consultants on golf club share prices, second quarter 2025",
                        "url": "https://insiderph.com/leechiu-manila-golf-club-memberships-climb-past-p190m-per-share",
                        "published": "2025-07-14", "publisher": "InsiderPH (Leechiu Property Consultants)"},
    "leechiu-2021-12": {"title": "Inquirer Business: Biz Buzz, hot clubs (Leechiu Property Consultants data)",
                        "url": "https://business.inquirer.net/?p=336890", "published": "2021-12-01", "publisher": "Inquirer (Leechiu Property Consultants)"},
    "philstar-2026-05": {"title": "The Philippine Star: A more inclusive golf culture (GG&A Club Shares listings as of 11 May 2026)",
                         "url": "https://www.philstar.com/business/2026/05/16/2528178/more-inclusive-golf-culture",
                         "published": "2026-05-16", "publisher": "The Philippine Star (GG&A Club Shares)"},
    "philstar-2018-12": {"title": "The Philippine Star: Manila Golf share price jumps 50% this year (G&W and GG&A bid and ask)",
                         "url": "https://pressreader.com/philippines/the-philippine-star/20181221/281934544055066",
                         "published": "2018-12-21", "publisher": "The Philippine Star (G&W, GG&A)"},
    "thigc-17a-2025": {"title": "Tagaytay Highlands International Golf Club: annual report, market value of security 2023 to 2025",
                       "url": "https://www.tagaytayhighlands.com/wp-content/uploads/2026/07/Tagaytay-Highlands-International-Golf-Club-Inc.1.pdf",
                       "published": "2026-07-01", "publisher": "Tagaytay Highlands International Golf Club (SEC filing)", "kind": "filing"},
    "tmgc-17a-2025": {"title": "Tagaytay Midlands Golf Club: annual report, market value of security 2023 to 2025",
                      "url": "https://www.tagaytayhighlands.com/wp-content/uploads/2026/07/Tagaytay-Midlands-Golf-Club-Inc_1.pdf",
                      "published": "2026-07-01", "publisher": "Tagaytay Midlands Golf Club (SEC filing)", "kind": "filing"},
    "listd-southwoods": {"title": "Listd.ph: Manila Southwoods share for sale, total price including taxes and transfer",
                         "url": "https://listd.ph/property/vacant-lot-for-sale-in-carmona-cabilang-baybay-fcfc46ee-d651-4872-a990-bbdd36342ffa",
                         "published": None, "publisher": "Listd.ph", "kind": "listing"},
    "pueblodeoro-club": {"title": "Pueblo de Oro Golf & Country Club: golf share prices sold by the club",
                         "url": "https://pueblodeoro.com/pueblo-de-oro-golf-country-club/?p=103", "published": None, "publisher": "Pueblo de Oro (club price)"},
    "malaysia4u-2026": {"title": "Malaysia4U: Private members clubs in Malaysia (resale market guide)",
                        "url": "https://malaysia4u.com/private-members-clubs-guide", "published": "2026-11-01", "publisher": "Malaysia4U"},
    "vinpearl-fees": {"title": "Vinpearl Golf: membership card prices and transfer policy",
                      "url": "https://vinpearl.com/vi/vinpearl-golf/costs", "published": "2023-01-01", "publisher": "Vinpearl Golf"},
    "sec-ph-issuers-2024": {"title": "Philippine SEC: issuers of proprietary and non-proprietary shares, as of 30 June 2024",
                            "url": "https://sec.gov.ph/wp-content/uploads/2024/07/2024List-of-Prop-and-Non-Prop-Issuers_as-of-30JUNE2024.pdf",
                            "published": "2024-06-30", "publisher": "Securities and Exchange Commission (Philippines)"},
}


def cls(uid, name, match=None, holder="individual", fee=None, fee_src=None, fee_note=None, default=False):
    k = {"uid": uid, "name": name, "residency": "any", "holder": holder, "transferable": True,
         "transfer_fee": fee, "subscription": None}
    if fee_src:
        k["transfer_fee_source"] = fee_src
    if fee_note:
        k["transfer_fee_note"] = fee_note
    if match:
        k["match"] = match
    if default:
        k["default"] = True
    return k


def club(cid, name, short, country, city, ink, website, classes, patterns, notes=None, watch=False):
    c = {"id": cid, "name": name, "short": short, "country": country, "city": city, "ink": ink, "website": website,
         "courses": [], "notes": notes or [], "classes": classes, "patterns": patterns}
    if watch:
        c["watch"] = True
    return c


MY_NOTE_KL = {"text": "Malaysia4U's 2026 guide puts KLGCC individual resale prices at RM200,000 or more, with the lowest club transfer fee at RM38,880 for a Bumiputera individual.",
              "source": "malaysia4u-2026"}

NEW_CLUBS = [
    # ---------- Malaysia ----------
    club("klgcc", "Kuala Lumpur Golf & Country Club (TPC Kuala Lumpur)", "KLGCC", "MY", "Kuala Lumpur", "#1F4E5F", "https://klgcc.com",
         [cls("FB-MY-KLGCC-IND", "Individual", default=True), cls("FB-MY-KLGCC-CORP", "Corporate", match="corporate|nominee", holder="corporate")],
         r"\bklgcc\b|kuala lumpur golf|tpc\s*(kl|kuala)", [MY_NOTE_KL]),
    club("saujana", "Saujana Golf & Country Club", "Saujana", "MY", "Shah Alam", "#5B4A2E", None,
         [cls("FB-MY-SAUJANA-SGL", "Single golf", default=True), cls("FB-MY-SAUJANA-FAM", "Family golf", match="family")],
         r"saujana"),
    club("glenmarie", "Glenmarie Golf & Country Club", "Glenmarie", "MY", "Shah Alam", "#2E5A3C", None,
         [cls("FB-MY-GLENMARIE-GOLF", "Golf", default=True)], r"glenmarie"),
    club("tropicana", "Tropicana Golf & Country Resort", "Tropicana", "MY", "Petaling Jaya", "#3D4F7A", None,
         [cls("FB-MY-TROPICANA-SGL", "Single golf", default=True), cls("FB-MY-TROPICANA-FAM", "Family golf", match="family")],
         r"tropicana\s*(golf|g\s*&|g&cc|country)"),
    club("kotapermai", "Kota Permai Golf & Country Club", "Kota Permai", "MY", "Shah Alam", "#6B3E3E", None,
         [cls("FB-MY-KOTAPERMAI-GOLF", "Golf", default=True)], r"kota\s*permai|\bkpgcc\b"),
    club("kgsaas", "Kelab Golf Sultan Abdul Aziz Shah", "KGSAAS", "MY", "Shah Alam", "#7A5C1F", None,
         [cls("FB-MY-KGSAAS-IND", "Individual", default=True), cls("FB-MY-KGSAAS-CORP", "Corporate", match="corp", holder="corporate")],
         r"\bkgsaas\b|sultan abd(ul)?\.?\s*aziz shah"),
    club("krp", "Kelab Rahman Putra Malaysia", "KRPM", "MY", "Sungai Buloh", "#4A3B6B", None,
         [cls("FB-MY-KRP-GOLF", "Golf, Malaysian", default=True)], r"rahman putra|\bkrpm\b"),
    club("mines", "The Mines Resort & Golf Club", "The Mines", "MY", "Seri Kembangan", "#2F5D62", None,
         [cls("FB-MY-MINES-GOLF", "Golf", default=True)], r"\bmines (resort|golf)|the mines\b"),
    club("bukitjalil", "Bukit Jalil Golf & Country Resort", "Bukit Jalil", "MY", "Kuala Lumpur", "#3E6B48", None,
         [cls("FB-MY-BUKITJALIL-GOLF", "Golf", default=True)], r"bukit jalil (golf|g\s*&)"),
    club("horizonhills", "Horizon Hills Golf & Country Club", "Horizon Hills", "MY", "Iskandar Puteri, Johor", "#2D5E7A", None,
         [cls("FB-MY-HORIZON-GOLF", "Golf", default=True)], r"horizon hills"),
    club("palmresort", "Palm Resort Golf & Country Club", "Palm Resort", "MY", "Senai, Johor", "#4F6B2E", None,
         [cls("FB-MY-PALM-GOLF", "Golf", default=True)], r"palm resort"),
    club("ponderosa", "Ponderosa Golf & Country Resort", "Ponderosa", "MY", "Johor Bahru", "#5E4B3C", None,
         [cls("FB-MY-PONDEROSA-GOLF", "Golf", default=True)], r"ponderosa"),
    club("tiara", "Tiara Melaka Golf & Country Club", "Tiara Melaka", "MY", "Ayer Keroh, Melaka", "#6B4A5E", None,
         [cls("FB-MY-TIARA-GOLF", "Golf", default=True)], r"tiara (melaka|golf)"),

    # ---------- Philippines ----------
    club("manilagolf", "Manila Golf & Country Club", "Manila Golf", "PH", "Makati", "#1E4A3A", None,
         [cls("FB-PH-MGCC-SHARE", "Proprietary share", default=True)], r"manila golf(?! (and|&) country estates)|\bmgcc\b",
         [{"text": "Manila Golf has 600 authorised proprietary shares, which is why so few come up for sale.", "source": "philstar-2026-05"}]),
    club("wackwack", "Wack Wack Golf & Country Club", "Wack Wack", "PH", "Mandaluyong", "#3B3F6E", None,
         [cls("FB-PH-WACK-SHARE", "Proprietary share", default=True)], r"wack\s*-?\s*wack",
         [{"text": "The Philippine Star put Wack Wack's monthly dues at about P12,000 in May 2026.", "source": "philstar-2026-05"}]),
    club("valleygolf", "Valley Golf & Country Club", "Valley Golf", "PH", "Antipolo", "#4D6A3A", "https://valleygolf.com.ph",
         [cls("FB-PH-VALLEY-SHARE", "Proprietary share", default=True)], r"valley golf"),
    club("alabang", "Alabang Country Club", "Alabang CC", "PH", "Muntinlupa", "#5A3E2B", None,
         [cls("FB-PH-ACC-SHARE", "Proprietary share", default=True)], r"alabang country club|\bacc share"),
    club("staelena", "Sta. Elena Golf & Country Club", "Sta. Elena", "PH", "Santa Rosa, Laguna", "#2B5C55", None,
         [cls("FB-PH-STAELENA-A", "Class A share", default=True)], r"st(a\.?|anta) elena golf|sta\.? elena (g|share|club)"),
    club("canlubang", "Canlubang Golf & Country Club", "Canlubang", "PH", "Calamba, Laguna", "#6A5A2E", None,
         [cls("FB-PH-CANLUBANG-SHARE", "Share", default=True)], r"canlubang"),
    club("southwoods", "Manila Southwoods Golf & Country Club", "Southwoods", "PH", "Carmona, Cavite", "#335E4A", None,
         [cls("FB-PH-SOUTHWOODS-SHARE", "Share", default=True)], r"southwoods"),
    club("orchardph", "The Orchard Golf & Country Club", "The Orchard", "PH", "Dasmariñas, Cavite", "#5C6B2E", None,
         [cls("FB-PH-ORCHARD-SHARE", "Share", default=True)], r"orchard golf"),
    club("riviera", "Riviera Golf Club", "Riviera", "PH", "Silang, Cavite", "#2E4F6B", None,
         [cls("FB-PH-RIVIERA-SHARE", "Share", default=True)], r"riviera golf"),
    club("baguiocc", "Baguio Country Club", "Baguio CC", "PH", "Baguio", "#3F5B3F", None,
         [cls("FB-PH-BAGUIO-SHARE", "Share", default=True)], r"baguio country club"),
    club("tagaytayhighlands", "Tagaytay Highlands International Golf Club", "Tagaytay Highlands", "PH", "Tagaytay", "#2D4B5E", "https://www.tagaytayhighlands.com",
         [cls("FB-PH-THIGC-SHARE", "Share", default=True)], r"tagaytay highlands"),
    club("midlands", "Tagaytay Midlands Golf Club", "Midlands", "PH", "Talisay, Batangas", "#4E5E2D", "https://www.tagaytayhighlands.com",
         [cls("FB-PH-TMGC-SHARE", "Share", default=True)], r"tagaytay midlands|midlands golf"),
    club("malarayat", "Mt. Malarayat Golf & Country Club", "Malarayat", "PH", "Lipa, Batangas", "#5E3F2E", None,
         [cls("FB-PH-MALARAYAT-SHARE", "Share", default=True)], r"malarayat"),
    club("anvaya", "Anvaya Cove Golf & Sports Club", "Anvaya Cove", "PH", "Morong, Bataan", "#2E5E6B", None,
         [cls("FB-PH-ANVAYA-SHARE", "Share", default=True)], r"anvaya"),
    club("sherwood", "Sherwood Hills Golf Club", "Sherwood Hills", "PH", "Trece Martires, Cavite", "#4B5E3A", None,
         [cls("FB-PH-SHERWOOD-SHARE", "Share", default=True)], r"sherwood hills"),
    club("pueblodeoro", "Pueblo de Oro Golf & Country Club", "Pueblo de Oro", "PH", "Cagayan de Oro", "#6B5A2E", "https://pueblodeoro.com",
         [cls("FB-PH-PDO-A", "Class A share (Filipino)", default=True)], r"pueblo de oro"),

    # ---------- Thailand (watched) ----------
    club("thaicc", "Thai Country Club", "Thai CC", "TH", "Chachoengsao", "#3A4F6B", None,
         [cls("FB-TH-TCC-MEM", "Membership", default=True)], r"thai country club", watch=True),
    club("alpine", "Alpine Golf & Sports Club", "Alpine", "TH", "Pathum Thani", "#2E5E4A", None,
         [cls("FB-TH-ALPINE-MEM", "Membership", default=True)], r"alpine golf", watch=True),
    club("nikanti", "Nikanti Golf Club", "Nikanti", "TH", "Nakhon Pathom", "#5E4A2E", None,
         [cls("FB-TH-NIKANTI-MEM", "Membership", default=True)], r"nikanti", watch=True),
    club("blackmountain", "Black Mountain Golf Club", "Black Mountain", "TH", "Hua Hin", "#2B2F3A", None,
         [cls("FB-TH-BMGC-MEM", "Lifetime membership", default=True)], r"black mountain", watch=True),
    club("siamcc", "Siam Country Club", "Siam CC", "TH", "Pattaya", "#6B2E3A", "https://siamcountryclub.com",
         [cls("FB-TH-SIAMCC-MEM", "Membership", default=True)], r"siam country club", watch=True),
    # ---------- Indonesia (watched) ----------
    club("pondokindah", "Pondok Indah Golf & Country Club", "Pondok Indah", "ID", "Jakarta", "#2E4A3E", None,
         [cls("FB-ID-PIGC-MEM", "Membership", default=True)], r"pondok indah", watch=True),
    club("damaiindah", "Damai Indah Golf", "Damai Indah", "ID", "Jakarta and Tangerang", "#3E5E2E", None,
         [cls("FB-ID-DAMAI-MEM", "Membership", default=True)], r"damai indah", watch=True),
    club("royalejakarta", "Royale Jakarta Golf Club", "Royale Jakarta", "ID", "Jakarta", "#4A2E5E", None,
         [cls("FB-ID-RJGC-MEM", "Membership", default=True)], r"royale jakarta", watch=True),
    club("rancamaya", "Rancamaya Golf & Country Club", "Rancamaya", "ID", "Bogor", "#2E5E5A", None,
         [cls("FB-ID-RANCAMAYA-MEM", "Membership", default=True)], r"rancamaya", watch=True),
    # ---------- Vietnam (watched) ----------
    club("longthanh", "Long Thanh Golf Club", "Long Thanh", "VN", "Dong Nai", "#2E4F3A", None,
         [cls("FB-VN-LTGC-MEM", "Membership card", default=True)], r"long th[aà]nh", watch=True),
    club("vgcc", "Vietnam Golf & Country Club", "VGCC", "VN", "Ho Chi Minh City", "#5E2E2E", None,
         [cls("FB-VN-VGCC-MEM", "Membership card", default=True)], r"vietnam golf (&|and) country|\bvgcc\b", watch=True),
    club("vinpearlgolf", "Vinpearl Golf", "Vinpearl Golf", "VN", "Hai Phong, Nha Trang, Phu Quoc, Nam Hoi An", "#2E3F6B", "https://vinpearl.com/vi/vinpearl-golf",
         [cls("FB-VN-VINPEARL-LT", "Long-term card", default=True)], r"vinpearl golf",
         [{"text": "Vinpearl Golf stopped issuing new member cards at its Hai Phong and Nha Trang courses from 2023. Cards of 10 years or more can be transferred for a fee of 10% of the club's current card price.",
           "source": "vinpearl-fees"}], watch=True),
    club("kingsisland", "BRG Kings Island Golf Resort", "Kings Island", "VN", "Hanoi", "#4B5E2E", None,
         [cls("FB-VN-KINGS-MEM", "Membership card", default=True)], r"kings island", watch=True),
]

SG_PATTERNS = {
    "sicc": r"\bsicc\b|singapore island country",
    "sentosa": r"sentosa",
    "tmcc": r"tanah\s*merah|\btmcc\b",
    "laguna": r"laguna national|laguna golf",
    "seletar": r"seletar",
    "orchid": r"orchid country|orchid club|orchid cc|\bocc\b",
    "warren": r"\bwarren\b",
    "changi": r"changi golf|changi cc|changi country",
    "keppel": r"\bkeppel\b",
}


def main():
    reg = json.loads(REG.read_text())
    reg["countries"] = {**COUNTRIES, **reg.get("countries", {})}
    for sid, s in SOURCES.items():
        reg["sources"].setdefault(sid, s)
    have = {c["id"] for c in reg["clubs"]}
    for c in reg["clubs"]:
        c.setdefault("country", "SG")
        c.setdefault("city", SG_CITY)
        if c["id"] in SG_PATTERNS:
            c.setdefault("patterns", SG_PATTERNS[c["id"]])
    added = 0
    for c in NEW_CLUBS:
        if c["id"] not in have:
            reg["clubs"].append(c)
            added += 1
    REG.write_text(json.dumps(reg, indent=1, ensure_ascii=False) + "\n")
    print(f"countries {len(reg['countries'])}, clubs {len(reg['clubs'])} (+{added}), sources {len(reg['sources'])}")


if __name__ == "__main__":
    main()
