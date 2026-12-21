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
# a Johor club advertised in S$ is kept, converted to ringgit (rate varies, so the price is checked separately)
got = [(e["club_id"], e["class_uid"], None if e["currency"] != "SGD" else e["price"], e["posted"]) for e in ev]
jb = next(e for e in ev if e["club_id"] == "horizonhills")
assert jb["currency"] == "MYR" and jb["original"] == {"price": 4200, "currency": "SGD"} and 10_000 < jb["price"] < 20_000
expect = [
 ("sicc", "FB-SG-SICC-ORD-L", 358000, "2026-11-25"), ("warren", "FB-SG-WARREN-GOLF", 13500, "2026-11-23"),
 ("warren", "FB-SG-WARREN-GOLF", 15000, "2026-11-22"), ("seletar", "FB-SG-SELETAR-ORD-L", 77000, "2026-11-16"),
 ("warren", "FB-SG-WARREN-SOC", 3188, "2026-11-18"), ("changi", "FB-SG-CHANGI-FULL", 7200, "2026-08-28"),
 ("laguna", "FB-SG-LAGUNA-FULL", 141888, "2026-11-05"), ("sentosa", "FB-SG-SENTOSA-ORD-F", 800000, "2026-10-27"),
 ("laguna", "FB-SG-LAGUNA-WKDY", 93000, "2026-10-29"), ("horizonhills", "FB-MY-HORIZON-GOLF", None, "2026-11-06"),
 ("warren", None, 7500, "2026-09-27"),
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
print(f"all checks passed: {len(ev)} listings classified, 1 Johor club converted to ringgit, the rest ignored (S$1 placeholder and similar)")


# ---------- Southeast Asia ----------
from classify import club_of as co, class_of as clo, plausible_price
assert co("Glenmarie Golf Club Membership", "MY") == "glenmarie"
assert co("Glenmarie Golf Club Membership", "SG") is None  # a Singapore search ignores non-Johor Malaysian clubs
assert clo("tropicana", "Tropicana Golf Club Family Membership for Lease") == (None, "For lease, not a sale")
assert clo("kotapermai", "Kota Permai Sports Club Membership") == (None, "Non-golf membership")
assert clo("tropicana", "Tropicana Golf Club Family Membership")[0] == "FB-MY-TROPICANA-FAM"
assert clo("klgcc", "KLGCC corporate 2 nominees")[0] == "FB-MY-KLGCC-CORP"
assert co("Wack Wack share for sale", "PH") == "wackwack" and co("Sta. Elena golf share A", "PH") == "staelena"
assert plausible_price(90_000_000, "PHP") and not plausible_price(90_000_000, "SGD")
my = to_events([{"title": "Saujana family golf membership", "price": 30000, "posted_ago": "3 days ago", "url": "https://www.carousell.com.my/p/x-123456789/"}],
               SEEN, "x", {}, "my")
assert my[0]["club_id"] == "saujana" and my[0]["currency"] == "MYR" and my[0]["source_id"] == "carousell-my" and my[0]["price"] == 30000

from sources.ph_filings import quarter_end, to_events as filing_events
assert quarter_end("March 2025") == "2025-03-31" and quarter_end("Dec. 2024") == "2024-12-31"
club = {"id": "midlands", "classes": [{"uid": "FB-PH-TMGC-SHARE", "default": True}]}
fe = filing_events({"quarters": [{"quarter_ended": "June 2025", "high": 2_500_000, "low": 2_400_000},
                                 {"quarter_ended": "June 2099", "high": 1, "low": 1}]}, club, "u", "ph-filings", SEEN)
assert len(fe) == 1 and fe[0]["price"] == 2_450_000 and fe[0]["posted"] == "2025-06-30"

from sources.partner_feeds import parse as feed_parse
csv_text = "club,membership,price,kind,posted\nGlenmarie,Golf,40200,ask,2026-11-20\nNowhere CC,Golf,1,ask,2026-11-29\n"
fev, issues = feed_parse(csv_text, {"id": "aneka", "name": "Aneka", "country": "MY", "url": "u"}, SEEN, {"glenmarie"})
assert len(fev) == 1 and fev[0]["club_id"] == "glenmarie" and fev[0]["source_id"] == "aneka" and len(issues) == 1

from sources.news_watch import to_events as news_events
ne_ok, ne_hold = news_events({"article_date": "2026-05-16", "prices": [
    {"club": "Manila Golf", "price": 200_000_000, "currency": "PHP", "kind": "market"},
    {"club": "Wack Wack", "price": 300_000_000, "currency": "PHP", "kind": "market"}]},
    "https://www.philstar.com/a", "PH", SEEN, {"manilagolf": 202_500_000, "wackwack": 90_000_000})
assert [e["club_id"] for e in ne_ok] == ["manilagolf"] and [e["club_id"] for e in ne_hold] == ["wackwack"]
_, held_untrusted = news_events({"prices": [{"club": "Manila Golf", "price": 200_000_000, "currency": "PHP", "kind": "market"}]},
                                "https://randomblog.example/a", "PH", SEEN, {})
assert len(held_untrusted) == 1
# the hand-check form: Google Forms columns, day-first dates, credited to the advert's site
hand_csv = ('Timestamp,club,membership,price,kind,posted,currency,link\n'
            '15/11/2026 10:00:00,Saujana Golf & Country Club (MY),Family golf,"30,000",Asking price,14/11/2026,MYR,https://www.carousell.com.my/p/1\n'
            '15/11/2026 10:05:00,Warren Golf & Country Club (SG),Golf,12000,Sold price,,SGD,\n')
hev, hissues = feed_parse(hand_csv, {"id": "hand-check", "name": "Hand", "hand": True, "country": "SG", "url": ""}, SEEN,
                          {"saujana", "warren"}, {"saujana golf & country club": "saujana", "warren golf & country club": "warren"})
assert [(e["club_id"], e["type"], e["posted"], e["source_id"]) for e in hev] == [
    ("saujana", "ask", "2026-11-14", "hand-carousell"), ("warren", "sale", "2026-11-15", "hand-other")] and not hissues, hev
print("southeast asia tests passed")
# a Johor club on a Singapore broker's board (Active Golf's Malaysia tab) is kept in ringgit with its S$ price
my = board_events("activegolf", {"rows": [{"club": "Palm Resort Berhad", "membership": "", "price_sgd": 4000, "price_kind": "indicative", "country": "MY"},
                                          {"club": "Starhill", "membership": "", "price_sgd": 3300, "price_kind": "indicative", "country": "MY"}]}, SEEN)
assert len(my) == 1 and my[0]["club_id"] == "palmresort" and my[0]["class_uid"] == "FB-MY-PALM-GOLF", my
assert my[0]["currency"] == "MYR" and my[0]["original"] == {"price": 4000, "currency": "SGD"} and 9_000 < my[0]["price"] < 20_000
assert my[0]["source_url"] == "https://activegolf.com.sg/"
# the source check: register decision first, then robots.txt read fresh, failing closed
from sources import gate
def robots(body, status=200, ctype="text/plain"):
    return lambda base: (status, ctype, body)
def blocked(url, purpose="prices", fetch=robots("")):
    gate._robots.clear()
    try:
        gate.check(url, purpose, fetch)
        return False
    except gate.Blocked:
        return True
assert not blocked("https://singolf.com/prices", fetch=robots("Sitemap: https://singolf.com/sitemap.xml"))
assert not blocked("https://www.teeup-golf.com/how%20to%20eng.htm", fetch=robots("", 404))
assert blocked("https://singolf.com/prices", fetch=robots("User-agent: *\nDisallow: /prices"))
assert blocked("https://singolf.com/prices", fetch=robots("User-agent: FirecrawlAgent\nDisallow: /"))
assert blocked("https://singolf.com/prices", fetch=robots("<!DOCTYPE html><title>One moment, please...</title>Please wait while your request is being verified", 200, "text/html"))
assert blocked("https://singolf.com/prices", fetch=robots("<html><title>Just a moment...</title></html>", 200, "text/html"))
assert not blocked("https://www.teeup-golf.com/how%20to%20eng.htm", fetch=robots("<html><title>404 Not Found</title><h1>Not Found</h1></html>", 200, "text/html"))
assert blocked("https://singolf.com/prices", fetch=robots("", 503))
assert blocked("https://singolf.com/prices", fetch=robots("User-agent: *\nContent-Signal: ai-input=no\nAllow: /"))
assert not blocked("https://singolf.com/prices", fetch=robots("User-agent: *\nContent-Signal: search=yes,ai-train=no\nAllow: /\nUser-agent: ClaudeBot\nDisallow: /"))
def boom(base): raise TimeoutError()
assert blocked("https://singolf.com/prices", fetch=boom)
assert blocked("https://www.carousell.sg/search/golf")           # hand only
assert blocked("https://jtmemberships.my/klgcc-golf-club/")       # no prices published: not a source
assert not blocked("https://countryclub.ph/", fetch=robots("User-agent: *\nAllow: /"))  # owner agreed
assert blocked("https://www.straitstimes.com/x")                  # terms forbid bots
assert not blocked("https://www.philstar.com/business/x", fetch=robots("User-agent: *\nAllow: /"))  # no clause against it
from sources.news_watch import _trusted
assert _trusted("https://www.philstar.com/x") and _trusted("https://www.inquirer.net/x")
assert not _trusted("https://www.straitstimes.com/x") and not _trusted("https://www.thestar.com.my/x") and not _trusted("https://example.com/x")
assert blocked("https://unknown-broker.example/prices")           # not in the register
assert blocked("https://www.sentosagolf.com/membership/")         # watch only, not for prices
assert not blocked("https://www.sentosagolf.com/membership/", "watch")
assert not blocked("https://manilasouthwoods.com/annual-report.pdf", "filing")
assert blocked("https://manilasouthwoods.com/members", "filing")
assert blocked("http://singolf.com/prices")
# countryclub.ph board: a selling price counts as the board's price, a buying price alone is history; other share classes are skipped
from sources.countryclub_ph import to_events as ph_events
ph = ph_events({"rows": [
    {"club": "Alabang Country Club", "details": "Country Club - Muntinlupa - Class A", "buying_php": 15000000, "selling_php": 16000000},
    {"club": "Wack Wack Golf & Country Club", "details": "Golf Club - Mandaluyong", "buying_php": 85000000, "selling_php": 0},
    {"club": "Sta. Elena Golf Club", "details": "Golf Club - Santa Rosa - Class B", "buying_php": 20000000, "selling_php": 22000000},
    {"club": "Manila Polo Club", "details": "Polo Club", "buying_php": 50000000, "selling_php": 0}]}, SEEN)
assert [(e["club_id"], e["type"], e["price"]) for e in ph] == [("alabang", "quote", 16000000), ("wackwack", "reported", 85000000)], ph
gate._robots.clear(); gate.SKIPPED.clear()
print("all pipeline tests passed")
