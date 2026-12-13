"""Builds the static site, once per language.

    python build.py                 # production build into dist/ (clean URLs)
    python build.py --preview       # self-contained preview into preview/ (relative links)
    BUILD_DATE=2026-11-30 python build.py

English pages live at the root, other languages under /ms/, /id/, /th/, /vi/, /zh/, /ja/, /ko/.
Pages are plain HTML so search engines and AI crawlers read every figure
without running JavaScript.
"""
from __future__ import annotations

import csv
import io
import json
import os
import posixpath
import re
from html import escape as html_escape
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor"))  # bundled Jinja2, so hosts need no pip install
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT))
from jinja2 import Environment, FileSystemLoader, select_autoescape  # noqa: E402
from markupsafe import Markup  # noqa: E402
from guilloche import rosette_svg, wave_band_data_uri  # noqa: E402
from i18n import I, LANGS  # noqa: E402
from ledger import load as load_events  # noqa: E402
from market import SYMBOL, build_market  # noqa: E402
from market import money as cash  # noqa: E402

PREVIEW = "--preview" in sys.argv
OUT = ROOT / ("preview" if PREVIEW else "dist")
SITE = json.loads((ROOT / "site.json").read_text())
AS_OF = date.fromisoformat(os.environ.get("BUILD_DATE", date.today().isoformat()))
MARKET = build_market(AS_OF)
CLUBS = {c["id"]: c for c in MARKET["clubs"]}
COUNTRIES = {k["code"]: k for k in MARKET["countries"]}
FX_FILE = ROOT / "data" / "fx.json"
FX = json.loads(FX_FILE.read_text()) if FX_FILE.exists() else {"date": None, "rates": {"SGD": 1}}
CURRENCIES = ["SGD", "USD", "CNY", "JPY", "KRW", "MYR", "IDR", "THB", "PHP", "VND", "HKD", "AUD", "GBP", "EUR"]
t, tm, n_ = I.t, I.tm, I.n


def fmt_date(s):
    return I.date(s)


def fmt_month(s):
    return I.month(s)


def fmt_year(s):
    return str(date.fromisoformat(s).year)


def year_frac(s):
    d = date.fromisoformat(s) if isinstance(s, str) else s
    return d.year + (d.timetuple().tm_yday - 1) / 365.25


def sgd(n):
    return "–" if n is None else f"S${n:,.0f}"


def sgd_short(n):
    if n is None:
        return "–"
    if n >= 1_000_000:
        return f"S${n / 1_000_000:.1f}m"
    if n >= 10_000:
        return f"S${n / 1000:.0f}k"
    return sgd(n)


ASSET_PREFIXES = ("/static/", "/api/")  # data files are caught by their file extension


def lp(path: str) -> str:
    """A page path in the current language (English has no prefix)."""
    return LANGS[I.code]["prefix"] + path


def make_url(current_path: str):
    """Link helper. current_path is the language-prefixed path of the page being built.
    Page links get the current language prefix; assets never do.
    Production: absolute clean URLs. Preview: relative file links."""
    def u(target: str, lang: str | None = None) -> str:
        is_asset = target.startswith(ASSET_PREFIXES) or "." in target.rsplit("/", 1)[-1]
        if not is_asset:
            target = LANGS[lang or I.code]["prefix"] + target
        if not PREVIEW:
            return target
        anchor = ""
        if "#" in target:
            target, anchor = target.split("#", 1)
            anchor = "#" + anchor
        query = ""
        if "?" in target:
            target, query = target.split("?", 1)
            query = "?" + query
        file = target.lstrip("/")
        if file == "" or file.endswith("/"):
            file += "index.html"
        here = current_path.lstrip("/")
        here_dir = posixpath.dirname(here + "index.html" if here.endswith("/") or here == "" else here)
        return posixpath.relpath(file, here_dir or ".") + query + anchor
    return u


# ---------- words that depend on the data ----------
def cls_name(k):
    return t(k["name"])


def status(co):
    s = t(co["status"])
    return s[:1].upper() + s[1:]


def basis_short(k):
    a, q = k["ask_count"], k["quote_count"]
    parts = ([n_("{count} listing", "{count} listings", a)] if a else []) + ([n_("{count} broker", "{count} brokers", q)] if q else [])
    return t(", ").join(parts) if parts else ""


def basis_line(k):
    if not k["indicative"]:
        return None
    a, q = k["ask_count"], k["quote_count"]
    if k["counted"] == 1:
        return t("From one listing") if a else t("From one broker's price board")
    if a and q:
        return t("Median of {a} and {q}, {lo} to {hi}", a=n_("{count} listing", "{count} listings", a),
                 q=n_("{count} broker price", "{count} broker prices", q), lo=cash(k["low"], k["currency"]), hi=cash(k["high"], k["currency"]))
    what = n_("{count} listing", "{count} listings", a) if a else n_("{count} broker price", "{count} broker prices", q)
    return t("Median of {what}, {lo} to {hi}", what=what, lo=cash(k["low"], k["currency"]), hi=cash(k["high"], k["currency"]))


def last_sale_text(k):
    ls = k.get("last_sale")
    if not ls:
        return None
    return t("Last done {price}: {broker}, {date}", price=cash(ls["price"], k["currency"]), broker=MARKET["sources"][ls["source_id"]]["publisher"], date=fmt_date(ls["posted"]))


def reference_text(k):
    """For a class with no live price: what the last reported price is and who reported it."""
    r = k.get("reference") if k else None
    if not r:
        return None
    return t("Reported by {source}, {month}", source=MARKET["sources"][r["source_id"]]["publisher"], month=fmt_month(r["posted"]))


FILING_NOTE = __import__("re").compile(r"^High and low bid (.+), quarter ended (\d{4}-\d{2}), from the club's annual report$")


def detail_text(d):
    """A record's note in the page language. Notes that follow a pattern are translated as a pattern."""
    if not d:
        return ""
    m = FILING_NOTE.match(d)
    if m:
        parts = m.group(1).split(" to ")
        rng = t("{lo} to {hi}", lo=parts[0], hi=parts[1]) if len(parts) == 2 else parts[0]
        return t("High and low bid {range}, quarter ended {month}, from the club's annual report", range=rng, month=fmt_month(m.group(2) + "-01"))
    return t(d)


FX_RATES = json.loads((ROOT / "data" / "fx.json").read_text())["rates"] if (ROOT / "data" / "fx.json").exists() else {"SGD": 1}


def to_sgd(n, cur):
    if not n:
        return 0
    return int(round(n / FX_RATES.get(cur, 1))) if cur in FX_RATES else 0


def ex(c):
    """Data a row of the club finder filters and sorts on."""
    price, live = price_of(c)
    types = set()
    for k in c["classes"]:
        nm = k["name"].lower()
        if c["country"] == "PH" or "share" in nm:
            types.add("share")
        elif k.get("holder") == "corporate" or "corporate" in nm:
            types.add("corporate")
        elif "family" in nm:
            types.add("family")
        else:
            types.add("individual")
    h = c["headline"]
    return {"country": c["country"].lower(), "v": to_sgd(price, c["currency"]), "live": int(bool(live)),
            "types": " ".join(sorted(types)), "n": (h["counted"] if h else 0), "years": c["years_left"] if c["years_left"] is not None else -1,
            "name": c["name"].lower(),
            "q": " ".join([c["name"], c["short"], c.get("city") or "", COUNTRIES[c["country"]]["name"], country_name(c["country"])]).lower()}


def country_of(c):
    return COUNTRIES[c["country"]]


def country_name(code):
    return t(COUNTRIES[code]["name"])


def in_country(code):
    """The country's name as it reads mid-sentence ("in the Philippines")."""
    return t("the Philippines") if code == "PH" else country_name(code)


def vs_prior_text(v):
    if not v:
        return None
    pct = ("+" if v["pct"] > 0 else "") + str(v["pct"]) + "%"
    return t("{pct} vs last sale", pct=pct) if v["type"] == "sale" else t("{pct} vs {month} report", pct=pct, month=fmt_month(v["posted"]))


def lease_pill_text(c):
    if c["closing_courses"] and len(c["closing_courses"]) == len(c["courses"]):
        return "seal", t("Closes {month}", month=fmt_month(c["lease_last"]))
    if c["closing_courses"]:
        return "seal", t("{course} closes {year}", course=c["closing_courses"][0]["name"], year=fmt_year(c["lease_first"]))
    return "quiet", t("To {year}", year=fmt_year(c["lease_last"]))


env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                  trim_blocks=True, lstrip_blocks=True)
# Links that came from outside (feeds, forms) are only ever http(s), never javascript: or data:.
env.filters["safe_url"] = lambda u: u if isinstance(u, str) and re.match(r"https?://[^\s<>\"']+$", u) else ""
env.globals.update(sgd_short=sgd_short, fmt_date=fmt_date, fmt_month=fmt_month, fmt_year=fmt_year, year_frac=year_frac,
                   site=SITE, market=MARKET, t=t, tm=tm, n_=n_, I=I, LANGS=LANGS, cls_name=cls_name, status=status,
                   basis_short=basis_short, basis_line=basis_line, last_sale_text=last_sale_text, vs_prior_text=vs_prior_text,
                   lease_pill_text=lease_pill_text, cash=cash, SYMBOL=SYMBOL, reference_text=reference_text, detail_text=detail_text, ex=ex, country_name=country_name,
                   COUNTRIES=COUNTRIES)

# ---------- shared visuals ----------
ROSETTES_SMALL = {c["id"]: rosette_svg((c["headline"] or c["classes"][0])["uid"], "currentColor", 40, "rosette rosette-sm", "lite")
                  for c in MARKET["clubs"]}
SEAL = rosette_svg("FAIRWAY-BOURSE-SEAL", "currentColor", None, "rosette rosette-seal", "full", "Fairway Bourse seal")
MARK = rosette_svg("FAIRWAY-BOURSE-SEAL", "currentColor", 26, "rosette rosette-mark", "lite")

# Words the browser script needs, sent to each page in that page's language.
JS_KEYS = [
    "You're tracking it", "We'll email you when the indicative price moves.", "Thank you for reporting a sale", "We check it against the club's records before it goes into the index. Your name is never published.", "Profile claim received", "We'll email you within two working days to verify your details.", "Message sent", "A person reads every message. We usually reply within two working days.", "A confirmation is on its way to {email}.", "That didn't go through", "Check your connection and try again. Nothing was saved.", "Done", "Try again",
    "Birdie is checking the record", "Hi, I'm Birdie. Ask me about membership prices, transfer fees, course leases or how the index works. I only answer from what Fairway Bourse has on record.",
    "Switch to light mode", "Switch to dark mode", "Menu", "Close", "Indicative price", "No listing in the last six months",
    "No recent listing", "Last seen asking {price} in {month}", "Ask the club", "Buyer pays in total", "Seller keeps", "{price} plus fee",
    "{price} less fee", "{years} years", "See every {club} listing", "Last seen asking in {month}; too old to count", "No listing recorded yet",
    "Please complete: {field}.", "This preview is not connected to a database yet, so nothing was sent.",
    "Done. We will email you when the price moves.", "Sale price received. Thank you.", "Profile claim received. We will email you to verify it.",
    "Message sent. We'll reply by email.", "That did not go through. Check your connection and try again.", "Sent.", "Now",
    "Ask me about membership prices, transfer fees, course leases or how the index works. I only answer from what this site has on record.",
    "Checking the record", "The assistant isn't switched on yet. Every price and source is on the club pages in the meantime.",
    "You've asked a lot of questions in a short time. Give it a few minutes and try again.",
    "That didn't go through. Check your connection and try again.",
    "Showing prices in {cur}, converted at this week's rates ({date}). Each membership is bought and sold in its own country's currency.",
    "Show local prices", "Local", "Last reported price", "No lease date", "Freehold or not published",
    "Showing {shown} of {total} clubs", "Showing all {total} clubs", "Show all {count} clubs", "Showing {total} club", "Showing {total} clubs",
]


# What each market is like, in plain words. Every string goes through t() where it is used.
COUNTRY_TEXT = {
    "SG": {
        "h1": "Singapore golf membership prices",
        "lede": "Transferable memberships at Singapore's private clubs, priced every week from public listings and three brokers' price boards. Most courses sit on state land leases, so the years left on the lease matter as much as the price.",
        "resale": "Yes. Most private clubs in Singapore have transferable memberships that owners sell through adverts and membership brokers. The club must approve the buyer and charges a transfer fee; buyer and seller agree who pays it.",
        "sources": "Public adverts recorded by hand, the price boards of Singolf Services, Tee Up Marketing and Active Golf Services, Tee Up's yearly prices back to 1990, the clubs' own fees and transfer records, and the Ministry of Law's lease announcements.",
        "buying": "A transferable membership: the right to use the club, which the club must approve you for. It lasts as long as the club holds its land lease.",
        "how": ["Public adverts recorded by hand, including Carousell Singapore", "Price boards of three membership brokers, every Monday",
                "Yearly prices back to 1990 from Tee Up Marketing", "Club fee pages and SICC's monthly transfer approvals", "Sale prices reported to us by owners"],
    },
    "MY": {
        "h1": "Malaysia golf membership prices",
        "lede": "Malaysian clubs sell transferable memberships, and owners resell them through adverts and membership brokers. Prices here are asking prices in ringgit. The club approves every buyer and charges a transfer fee on every sale.",
        "resale": "Yes. Most proprietary golf clubs in Malaysia allow members to sell their membership. You agree a price with the seller, the club approves you, and the club's transfer fee is paid on top unless the advert says it is included.",
        "sources": "Adverts we record by hand, because Carousell Malaysia and Mudah.my do not allow automated collection, price feeds from brokers who agree to share them, and prices reported in the press.",
        "buying": "A transferable membership: the right to use the club, which the club must approve you for. Most Malaysian golf clubs also charge a transfer fee and a monthly subscription. Family and single memberships are priced separately.",
        "how": ["Adverts recorded by hand from Carousell Malaysia", "Adverts recorded by hand from Mudah.my, which does not allow automated collection",
                "Price feeds from brokers who agree to share them", "Prices reported in the Malaysian press, checked monthly", "Sale prices reported to us by owners"],
    },
    "PH": {
        "h1": "Philippine golf club share prices",
        "lede": "Philippine golf clubs are owned by their members through proprietary shares. The shares are registered with the SEC and change hands through licensed club share brokers. Owning a share does not make you a member: the club still has to accept you. Prices here are in pesos.",
        "resale": "Yes, by buying a share from an existing shareholder, usually through a licensed club share broker. The club must then approve you as a member, and transfer fees and taxes apply on top of the share price.",
        "sources": "Prices reported by club share brokers and Leechiu Property Consultants in the press, the high and low bid prices that each club lists in its annual report to the SEC, and public adverts recorded by hand.",
        "buying": "A proprietary share in the club, registered with the SEC. The share gives you the right to apply for membership; the club must still accept you. Some clubs also lease shares out to non-owners for a yearly fee.",
        "how": ["Prices reported by club share brokers and Leechiu Property Consultants in the press, checked monthly",
                "Quarterly high and low bid prices from the clubs' annual reports to the SEC, checked monthly",
                "Adverts recorded by hand from Carousell Philippines", "Sale prices reported to us by owners"],
    },
    "TH": {
        "h1": "Thailand golf membership prices",
        "lede": "Most Thai clubs sell memberships themselves, often as lifetime or long-term memberships, and many cannot be transferred. Resale prices are rarely published. We watch the main clubs and add a price as soon as one is reported.",
        "resale": "Sometimes. Some Thai clubs allow a membership to be transferred for a fee, and some memberships come bundled with property on the course. Many cannot be resold at all, so ask the club before you agree anything.",
        "sources": "Prices reported in the Thai and regional press, checked monthly, and sale prices reported to us by owners.",
        "buying": "Usually a lifetime or long-term membership sold by the club. Whether it can be transferred depends on the club's rules.",
        "how": ["Prices reported in the press, checked monthly", "Sale prices reported to us by owners"],
    },
    "ID": {
        "h1": "Indonesia golf membership prices",
        "lede": "Indonesian clubs mostly sell memberships themselves, and resale happens privately. We watch the main Jakarta clubs and add a price as soon as one is reported.",
        "resale": "At some clubs, yes, through private sales that the club approves. Resale prices are rarely published, so ask the club about its transfer rules first.",
        "sources": "Prices reported in the Indonesian press, checked monthly, and sale prices reported to us by owners.",
        "buying": "A membership sold by the club or, at some clubs, transferred from an existing member with the club's approval.",
        "how": ["Prices reported in the press, checked monthly", "Sale prices reported to us by owners"],
    },
    "VN": {
        "h1": "Vietnam golf membership prices",
        "lede": "Vietnamese clubs sell long-term member cards. Some can be transferred for a fee: Vinpearl Golf, for example, charges 10% of its current card price on cards of 10 years or more. Resale prices are rarely published, so we watch the main clubs and add a price as soon as one is reported.",
        "resale": "At some clubs, yes. Long-term member cards can often be transferred for a fee set by the club. Short-term cards usually cannot.",
        "sources": "Prices reported in the Vietnamese press, checked monthly, the clubs' own published card prices, and sale prices reported to us by owners.",
        "buying": "A member card for a fixed term, sold by the club. Long-term cards can often be transferred for a fee.",
        "how": ["Prices reported in the press, checked monthly", "Clubs' own published card prices", "Sale prices reported to us by owners"],
    },
}


def tool_data():
    data = {"as_of": MARKET["as_of"], "clubs": []}
    for c in MARKET["clubs"]:
        if not c["has_page"]:
            continue
        data["clubs"].append({
            "id": c["id"], "name": c["name"], "short": c["short"], "years_left": c["years_left"], "has_lease": c["has_lease"],
            "currency": c["currency"], "country": c["country"], "url_path": lp(f"/clubs/{c['id']}/"),
            "classes": [{"uid": k["uid"], "name": cls_name(k), "indicative": k["indicative"], "low": k.get("low"),
                         "high": k.get("high"), "counted": k["counted"], "transfer_fee": k["transfer_fee"], "basis_line": basis_line(k),
                         "per_year": k["per_year"], "last_seen": k.get("last_seen"),
                         "reference": k["reference"] and {"price": k["reference"]["price"], "posted": k["reference"]["posted"], "text": reference_text(k)}}
                        for k in c["classes"]],
        })
    return data


def headline(cid):
    h = CLUBS[cid]["headline"]
    return h["indicative"] if h else None


# ---------- FAQs ----------
def sg_clubs():
    return [c for c in MARKET["clubs"] if c["country"] == "SG"]


def price_of(c):
    """(price, is_indicative) for a club: the indicative price, else the last reported price."""
    if c["headline"]:
        return c["headline"]["indicative"], True
    if c["reference"]:
        return c["reference"]["reference"]["price"], False
    return None, False


def country_range(code):
    priced = [(c, price_of(c)[0]) for c in MARKET["clubs"] if c["country"] == code and price_of(c)[0]]
    if not priced:
        return None
    lo = min(priced, key=lambda x: x[1])
    hi = max(priced, key=lambda x: x[1])
    return lo, hi


def home_faqs():
    sg = sg_clubs()
    priced = [c for c in sg if c["headline"]]
    fees = [k["transfer_fee"] for c in sg for k in c["classes"] if k["transfer_fee"]]
    if priced:
        lo = min(priced, key=lambda c: c["headline"]["indicative"])
        hi = max(priced, key=lambda c: c["headline"]["indicative"])
        cost = t("As of {date}, indicative prices run from {lo} at {lo_club} to {hi} at {hi_club}.", date=fmt_date(MARKET["as_of"]),
                 lo=sgd(lo["headline"]["indicative"]), lo_club=lo["name"], hi=sgd(hi["headline"]["indicative"]), hi_club=hi["name"])
    else:
        cost = t("This week's listings are still being collected.")
    covered = t(", ").join(country_name(k["code"]) for k in MARKET["countries"])
    return [
        {"q": t("Which countries does Fairway Bourse cover?"),
         "a": t("{countries}. Singapore, Malaysia and the Philippines have open resale markets, so their clubs carry prices every week. "
                "In Thailand, Indonesia and Vietnam most memberships are sold by the clubs themselves and resale prices are rarely published, "
                "so we watch the main clubs and add a price as soon as one is reported.", countries=covered)},
        {"q": t("How much does a golf club membership cost in Singapore?"),
         "a": cost + " " + t("Clubs also charge a transfer fee, from {lo} to {hi} for the memberships we track, plus a monthly subscription.",
                             lo=sgd(min(fees)), hi=sgd(max(fees)))},
        {"q": t("Which Singapore golf courses are closing?"),
         "a": t("Warren Golf & Country Club (lease ends 31 Oct 2030) and Orchid Country Club (31 Dec 2030) will not have their leases renewed and the land is zoned for housing. "
                "Keppel Club's Sime course and SICC's Bukit course end on 31 Dec 2030 and become a public course. Tanah Merah's Garden course ends on 31 Dec 2035. "
                "The public Mandai Executive Golf Course closes on 31 Dec 2026. Source: Ministry of Law, 7 July 2025.")},
        {"q": t("Is the indicative price what I would get if I sold?"),
         "a": t("Not exactly. It is the median of asking prices from listings in the last six months and the current prices on brokers' published price boards. "
                "Sellers often accept less, and transfer fees and agent fees change what each side ends up paying or receiving. "
                "Brokers' last completed sales are shown next to it on each club page.")},
        {"q": t("Who pays the transfer fee when a membership is sold?"),
         "a": t("Buyer and seller agree it between them. Orchid Country Club's rules, for example, ask both sides to state whether the agreed price includes the transfer fee. "
                "Always confirm which way a quoted price works.")},
        {"q": t("How often are prices updated?"),
         "a": t("Every Monday. Each club page shows the date of every listing and broker price counted.")},
        {"q": t("Where does the data come from?"),
         "a": t("In Singapore: public adverts recorded by hand, the price boards of three membership brokers (Singolf Services, Tee Up Marketing and Active Golf Services), "
                "Tee Up's yearly price history back to 1990, the clubs' own published fees and transfer records, and government lease announcements. "
                "In Malaysia and the Philippines: public adverts, prices reported by brokers and the press, and Philippine clubs' annual reports to the SEC. "
                "Every figure links to its source.")},
    ]


def country_faqs(code):
    k = COUNTRIES[code]
    name = in_country(code)
    rng = country_range(code)
    out = []
    if rng:
        (lo_c, lo), (hi_c, hi) = rng
        cur = k["currency"]
        out.append({"q": t("How much does a golf membership cost in {country}?", country=name),
                    "a": t("Among the clubs we track, prices run from {lo} at {lo_club} to {hi} at {hi_club} as of {date}.",
                           lo=cash(lo, cur), lo_club=lo_c["name"], hi=cash(hi, cur), hi_club=hi_c["name"], date=fmt_date(MARKET["as_of"]))
                         + " " + t("Where a club has no live listing, the figure is its last reported price, and the club page says who reported it and when.")})
    else:
        out.append({"q": t("How much does a golf membership cost in {country}?", country=name),
                    "a": t("We have not recorded a resale price in {country} yet. Clubs here mostly sell memberships themselves, so ask the club for its current price. "
                           "If you have bought or sold one, reporting the price helps everyone.", country=name)})
    out.append({"q": t("Can I buy a membership from another member in {country}?", country=name), "a": t(COUNTRY_TEXT[code]["resale"])})
    out.append({"q": t("Where do the {country} prices come from?", country=country_name(code)), "a": t(COUNTRY_TEXT[code]["sources"])})
    return out


def club_summary(c):
    """One plain sentence a reader or an answer engine can lift as it is."""
    h, r, cur = c["headline"], c["reference"], c["currency"]
    if h:
        fee = t(", plus a {fee} transfer fee", fee=cash(h["transfer_fee"], cur)) if h["transfer_fee"] else ""
        return t("As of {date}, a {club} {cls} membership costs about {price}{fee}.", date=fmt_date(MARKET["as_of"]), club=c["short"],
                 cls=cls_name(h).lower() if I.code == "en" else cls_name(h), price=cash(h["indicative"], cur), fee=fee)
    if r:
        return t("{club}'s last reported price is {price} ({cls}), reported in {month}.", club=c["short"], price=cash(r["reference"]["price"], cur),
                 cls=cls_name(r).lower() if I.code == "en" else cls_name(r), month=fmt_month(r["reference"]["posted"]))
    return ""


def club_faqs(c):
    h = c["headline"]
    cur = c["currency"]
    out = []
    yr = AS_OF.year
    if h:
        a = t("The indicative price for a {club} {cls} membership is {price} as of {date}.", club=c["short"], cls=cls_name(h).lower() if I.code == "en" else cls_name(h),
              price=cash(h["indicative"], cur), date=fmt_date(MARKET["as_of"])) + " " + basis_line(h) + t(".")
        if last_sale_text(h):
            a += " " + last_sale_text(h) + t(".")
        out.append({"q": t("How much is a {club} membership in {year}?", club=c["short"], year=yr), "a": a})
    elif c["reference"]:
        r = c["reference"]
        a = t("The last reported price for {club} ({cls}) is {price}, reported by {source} in {month}.", club=c["short"], cls=cls_name(r),
              price=cash(r["reference"]["price"], cur), source=MARKET["sources"][r["reference"]["source_id"]]["publisher"], month=fmt_month(r["reference"]["posted"]))
        a += " " + t("No live listing has been recorded in the last six months, so there is no indicative price yet.")
        out.append({"q": t("How much is a {club} membership in {year}?", club=c["short"], year=yr), "a": a})
    else:
        ls = c["classes"][0].get("last_seen")
        a = t("No {club} membership has been listed in the last six months.", club=c["short"])
        if ls:
            a += " " + t("The last listing we saw asked {price} in {month}.", price=cash(ls["price"], cur), month=fmt_month(ls["posted"]))
        out.append({"q": t("How much is a {club} membership in {year}?", club=c["short"], year=yr), "a": a})
    fee_bits = [f"{cls_name(k)}: {cash(k['transfer_fee'], cur)}" for k in c["classes"] if k["transfer_fee"]]
    if fee_bits:
        out.append({"q": t("What is the {club} membership transfer fee?", club=c["short"]),
                    "a": t("; ").join(fee_bits) + t(".") + " " + t("Fees change, so confirm with the club before you agree a price.")})
    if c["has_lease"]:
        courses = t("; ").join(t("{course} course to {date} ({status})", course=co["name"], date=fmt_date(co["lease_end"]), status=t(co["status"])) for co in c["courses"])
        out.append({"q": t("When does {club}'s lease end?", club=c["name"]), "a": courses + t(".") + " " + t("Source: Ministry of Law.")})
    else:
        out.append({"q": t("What exactly am I buying at {club}?", club=c["short"]), "a": t(COUNTRY_TEXT[c["country"]]["buying"])})
    if h and h["per_year"]:
        out.append({"q": t("How much does a year of golf at {club} cost?", club=c["short"]),
                    "a": t("At the indicative price of {price} and {years} years of lease left, about {per_year} per year before monthly fees and the transfer fee.",
                           price=cash(h["indicative"], cur), years=c["years_left"], per_year=cash(h["per_year"], cur))})
    return out


def faq_ld(faqs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": LANGS[I.code]["html"],
            "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}


def crumbs_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE["url"] + lp(p)} for i, (n, p) in enumerate(items)]}


def org_ld():
    ld = {"@context": "https://schema.org", "@type": "Organization", "name": SITE["name"], "url": SITE["url"],
          "logo": SITE["url"] + "/favicon.svg", "areaServed": [k["code"] for k in MARKET["countries"]],
          "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "url": SITE["url"] + "/contact/",
                           "availableLanguage": [LANGS[c]["name"] for c in LANGS]}}
    if SITE.get("contact_email"):
        ld["email"] = SITE["contact_email"]
    return ld


def site_ld():
    return {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["url"] + lp("/"), "inLanguage": LANGS[I.code]["html"]}


def dataset_description():
    text = t("Weekly golf club membership and club share prices for Singapore, Malaysia and the Philippines, with transfer fees, Singapore land lease dates and the source and date of every figure. Prices come from public listings, club annual reports, news reports and sales reported by members, and are checked every Monday.")
    # Google rejects Dataset descriptions under 50 characters, so fail the build rather than publish one.
    if len(text) < 50:
        raise SystemExit(f"Dataset description too short in {I.code}: {len(text)} characters")
    return text


def dataset_ld():
    return {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": t("Southeast Asia golf club membership price index"),
        "description": dataset_description(),
        "url": SITE["url"] + lp("/data/"), "license": SITE["url"] + lp("/data/") + "#licence", "creator": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"]},
        "isAccessibleForFree": False, "spatialCoverage": [t(k["name"]) for k in MARKET["countries"]],
        "temporalCoverage": f"1990-07-01/{MARKET['as_of']}", "dateModified": MARKET["as_of"], "inLanguage": LANGS[I.code]["html"],
        "keywords": ["golf club membership", "Singapore", "Malaysia", "Philippines", "club shares", "membership price", "SICC", "Manila Golf", "KLGCC", "transfer fee", "golf course lease"],
        "variableMeasured": ["Indicative price (local currency)", "Last reported price (local currency)", "Transfer fee (local currency)", "Monthly subscription", "Land lease end date"],
    }


def history_for(c):
    h = c["headline"] or c["reference"]
    if not h or not h["history"]:
        return None, None
    pts = [{"date": e["posted"], "price": e["price"], "kind": "Sold" if e["type"] == "sale" else "Reported"} for e in h["history"]]
    first = min(e["posted"] for e in h["history"])[:4]
    if h.get("indicative"):
        pts.append({"date": MARKET["as_of"], "price": h["indicative"], "kind": "Now"})
        title = t("{cls}, {first} to this week", cls=cls_name(h), first=first)
    else:
        title = t("{cls}, {first} to {last}", cls=cls_name(h), first=first, last=max(e["posted"] for e in h["history"])[:4])
    return {"points": pts, "ink": c["ink"], "currency": c["currency"]}, title


def render(template, path, page, **ctx):
    """path is the English path; the page is written under the current language's prefix."""
    full = lp(path)
    u = make_url(full)
    webpage = {"@context": "https://schema.org", "@type": page.get("ld_type", "WebPage"), "name": page["title"].split(" | ")[0], "description": page["description"],
               "url": SITE["url"] + full, "inLanguage": LANGS[I.code]["html"], "dateModified": MARKET["as_of"],
               "isPartOf": {"@type": "WebSite", "name": SITE["name"], "url": SITE["url"] + "/"},
               "publisher": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"] + "/"}}
    page = {**page, "jsonld": [webpage] + list(page.get("jsonld") or []), "path": full, "en_path": path,
            "alternates": [{"hreflang": LANGS[code]["hreflang"], "href": SITE["url"] + LANGS[code]["prefix"] + path, "code": code,
                            "name": LANGS[code]["name"], "link": u(path, code)} for code in (["en"] if page.get("en_only") else LANGS)]}
    public_config = {"supabase_url": SITE["supabase_url"], "supabase_anon_key": SITE["supabase_anon_key"], "preview": PREVIEW,
                     "base": (u("/")[:-len("index.html")] if PREVIEW else "/"), "lang": I.code, "intl": LANGS[I.code]["intl"],
                     "fx": {"date": FX.get("date"), "rates": {c: FX["rates"][c] for c in CURRENCIES if c in FX["rates"]},
                            "default": LANGS[I.code]["currency"], "source": FX.get("source")},
                     "i18n": {k: t(k) for k in JS_KEYS}}
    html = env.get_template(template).render(page=page, u=u, rosette_mark=MARK, seal=SEAL, rosettes_small=ROSETTES_SMALL,
                                             public_config=public_config, tool_data=tool_data(), currencies=CURRENCIES, **ctx)
    file = OUT / (full.lstrip("/") + ("index.html" if full.endswith("/") else ""))
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(html)
    return full


def build_language(code):
    I.use(code)
    paths = []
    priced = [c for c in MARKET["clubs"] if c["headline"] or c["reference"]]
    week_of = AS_OF - timedelta(days=AS_OF.weekday())
    warren, changi = CLUBS["warren"], CLUBS["changi"]
    home_q = home_faqs()
    open_markets = [k for k in MARKET["countries"] if k["tier"] != "thin"]
    paths.append(render("home.html", "/", {
        "title": t("Golf membership prices in Singapore and Southeast Asia, updated weekly") + " | " + SITE["name"],
        "description": t("What golf memberships and club shares are asking this week in Singapore, Malaysia and the Philippines: SICC, Sentosa, Manila Golf, Wack Wack, Saujana, Tropicana and more, with transfer fees and sources. Updated every Monday."),
        "section": "home", "jsonld": [org_ld(), site_ld(), dataset_ld(), faq_ld(home_q)],
    }, faqs=home_q, priced_clubs=len(priced), week_of=week_of.isoformat(), open_markets=open_markets,
        thin_markets=[k for k in MARKET["countries"] if k["tier"] == "thin"], sg=sg_clubs(),
        mgcc=CLUBS["manilagolf"],
        sicc_ask=headline("sicc"), sicc_meeting_value=round(26 * headline("sicc"), -5) if headline("sicc") else None,
        tmcc_ask=headline("tmcc"),
        warren_ask=headline("warren"), warren_years=warren["years_left"], warren_per_year=(warren["headline"] or {}).get("per_year"),
        changi_ask=headline("changi"), changi_years=changi["years_left"], changi_per_year=(changi["headline"] or {}).get("per_year")))

    for k in MARKET["countries"]:
        code, slug = k["code"], k["slug"]
        text = COUNTRY_TEXT[code]
        cc = [c for c in MARKET["clubs"] if c["country"] == code]
        faqs = country_faqs(code)
        path = f"/markets/{slug}/"
        ld = [crumbs_ld([(t("Index"), "/"), (t("Countries"), "/markets/"), (country_name(code), path)]), faq_ld(faqs)]
        rng = country_range(code)
        desc = t(text["lede"])
        if rng:
            desc = t("{country} golf membership prices from {lo} to {hi} as of {date}.", country=country_name(code), lo=cash(rng[0][1], k["currency"]),
                     hi=cash(rng[1][1], k["currency"]), date=fmt_date(MARKET["as_of"])) + " " + t("Every club, price and source, updated every Monday.")
        paths.append(render("country.html", path, {
            "title": t(text["h1"]) + " " + str(AS_OF.year) + " | " + SITE["name"], "description": desc, "section": "markets",
            "kind": "country", "h1": t(text["h1"]), "lede": t(text["lede"]), "jsonld": ld,
        }, country=k, country_clubs=cc, priced_clubs=[c for c in cc if c["has_page"]], watched=[c for c in cc if not c["has_page"]],
            how=[t(x) for x in text["how"]], faqs=faqs, summary=faqs[0]["a"]))

    for c in MARKET["clubs"]:
        if not c["has_page"]:
            continue
        h = c["headline"]
        cur = c["currency"]
        listings = []
        for k in c["classes"]:
            for e in k["listings"]:
                listings.append({**e, "class_name": cls_name(k)})
        for e in c["unclassified"]:
            listings.append({**e, "class_name": t("Type not stated")})
        for e in listings:
            e["stale"] = (AS_OF - date.fromisoformat(e["posted"])).days > MARKET["window_days"]
        listings.sort(key=lambda e: e["posted"], reverse=True)
        series, htitle = history_for(c)
        faqs = club_faqs(c)
        ld = [crumbs_ld([(t("Index"), "/"), (country_name(c["country"]), f"/markets/{country_of(c)['slug']}/"), (c["short"], f"/clubs/{c['id']}/")]), faq_ld(faqs)]
        course = {"@context": "https://schema.org", "@type": "GolfCourse", "name": c["name"]}
        if c.get("website"):
            course["sameAs"] = c["website"]
        if c.get("address"):
            course["address"] = {"@type": "PostalAddress", "streetAddress": c["address"], "addressCountry": c["country"]}
        elif c.get("city"):
            course["address"] = {"@type": "PostalAddress", "addressLocality": c["city"], "addressCountry": c["country"]}
        ld.append(course)
        if h:
            ld.append({"@context": "https://schema.org", "@type": "Product", "name": f"{c['name']} {h['name'].lower()} membership",
                       "category": "Golf club membership", "productID": h["uid"],
                       "offers": {"@type": "AggregateOffer", "priceCurrency": cur, "lowPrice": h["low"], "highPrice": h["high"],
                                  "offerCount": h["counted"], "availability": "https://schema.org/InStock"}})
        class_rosettes = {k["uid"]: rosette_svg(k["uid"], "currentColor", None, "rosette rosette-big", "full", f"Rosette for {k['uid']}") for k in c["classes"]}
        club_data = {"currency": cur, "classes": [{**{key: k.get(key) for key in ("uid", "indicative", "low", "high", "counted", "transfer_fee", "subscription", "per_year", "last_seen")},
                                  "name": cls_name(k), "basis_line": basis_line(k), "last_sale_text": last_sale_text(k),
                                  "reference": k["reference"] and {"price": k["reference"]["price"], "posted": k["reference"]["posted"], "text": reference_text(k)},
                                  "vs_prior": k.get("vs_prior") and {**k["vs_prior"], "text": vs_prior_text(k["vs_prior"])}} for k in c["classes"]]}
        sids = [co["source"] for co in c["courses"]] + [n["source"] for n in c["notes"]]
        for k in c["classes"]:
            sids += [k.get("transfer_fee_source"), k.get("subscription_source")] + [e["source_id"] for e in k["listings"] + k["history"] + k["quotes"]]
        sids += [e["source_id"] for e in c["unclassified"]]
        club_sources = list(dict.fromkeys(x for x in sids if x))
        when = fmt_month(AS_OF)
        r = c["reference"]
        if h:
            desc = t("{club} membership is {price} ({cls}) as of {date}.", club=c["name"], price=cash(h["indicative"], cur), cls=cls_name(h), date=fmt_date(MARKET["as_of"])) + " "
            if h.get("transfer_fee"):
                desc += t("Transfer fee {fee}.", fee=cash(h["transfer_fee"], cur)) + " "
            if c["ask_count"]:
                desc += t("{n} for sale now.", n=c["ask_count"]) + " "
        elif r:
            desc = t("{club} last reported price: {price} ({cls}), {month}.", club=c["name"], price=cash(r["reference"]["price"], cur), cls=cls_name(r), month=fmt_month(r["reference"]["posted"])) + " "
        else:
            desc = t("{club} membership prices.", club=c["name"]) + " "
        desc += t("Every listing, broker price, transfer fee, monthly fee and lease date, with sources.") if c["has_lease"] else t("Every listing, reported price and source, updated every Monday.")
        headline_price = cash(h["indicative"], cur) if h else cash(r["reference"]["price"], cur) if r else t("latest listings")
        word = t("share price") if c["country"] == "PH" else t("membership price")
        # searchers type the full club name ("keppel club", "alabang country club"), so use it when it fits
        tname = c["name"] if len(c["name"]) <= 26 else c["short"]
        title = t("{club} {word} {when}: {price}", club=tname, word=word, when=when, price=headline_price)
        if c["ask_count"] and len(title) < 58:
            title += t(", {n} for sale", n=c["ask_count"])
        paths.append(render("club.html", f"/clubs/{c['id']}/", {
            "title": title + " | " + SITE["name"],
            "description": desc, "section": "clubs", "club": c, "jsonld": ld,
        }, club=c, country=country_of(c), buying=t(COUNTRY_TEXT[c["country"]]["buying"]), summary=club_summary(c), all_listings=listings, history_series=series, history_title=htitle, faqs=faqs, class_rosettes=class_rosettes, club_data=club_data, club_sources=club_sources))

    simple = [
        ("markets", "/markets/", t("Golf membership prices by country"), t("Six markets, from open resale markets with weekly prices to ones where we are still waiting for the first published price."),
         t("Golf club membership prices in Southeast Asia by country"), t("Golf membership and club share prices in Singapore, Malaysia, the Philippines, Thailand, Indonesia and Vietnam, with how each market works.")),
        ("clubs", "/clubs/", t("Golf club membership prices by club"), t("Every club we track, by country, highest price first."),
         t("Southeast Asia golf club membership prices by club"), t("Prices, listing counts and sources for every golf club we track in Singapore, Malaysia and the Philippines.")),
        ("value", "/value/", t("Value a golf club membership"), t("The going price, what the transfer fee adds, and the years of golf the lease still covers."),
         t("Golf membership valuation tool"), t("Estimate what a golf club membership in Singapore, Malaysia or the Philippines is worth: going price, transfer fee and, in Singapore, lease left and price per lease year.")),
        ("leases", "/leases/", t("Singapore golf course lease expiry dates"), t("Which courses close, when, and what happens to the land."),
         t("When Singapore golf courses close: Keppel, Orchid, Warren and SICC Bukit"), t("Keppel Club, Orchid, Warren and SICC's Bukit course close at the end of 2030, Tanah Merah's Garden course in 2035. Every Singapore golf lease date, and what it does to membership prices.")),
        ("method", "/method/", t("How we measure membership prices"), t("Plain rules, applied the same way every week."),
         t("How the {name} is calculated", name=SITE["name"]), t("Sources, the indicative price method and the checks behind every figure.")),
        ("report", "/report-a-sale/", t("Report a sale price"), t("Tell us what a membership actually sold for. Names are never published."),
         t("Report a golf membership sale price"), t("Report the price a golf club membership or club share sold for, in any country we cover, to make the index more accurate for every owner.")),
        ("brokers", "/brokers/", t("For membership brokers"), t("Get your name on the listings you bring, and enquiries sent straight to you."),
         t("For golf membership brokers"), t("Claim a verified broker profile on the Fairway Bourse. No commission on your deals.")),
        ("data", "/data/", t("Data requests"), t("Price histories and market figures for journalists, researchers, clubs and valuers, on request."),
         t("Golf membership price data requests"), t("Ask Fairway Bourse for golf club membership price histories and market figures for Singapore, Malaysia and the Philippines.")),
        ("contact", "/contact/", t("Contact us"), t("Questions about a price, a club, buying or selling, our data, or working together. A person reads every message."),
         t("Contact {name}", name=SITE["name"]), t("Get in touch with Fairway Bourse about golf membership prices in Southeast Asia, listings, data use, brokers or partnerships.")),
    ]
    for kind, path, h1, lede, title, desc in simple:
        ld = [crumbs_ld([(t("Index"), "/"), (h1, path)])]
        if kind == "data":
            ld.append(dataset_ld())
        if kind == "contact":
            ld.append({"@context": "https://schema.org", "@type": "ContactPage", "name": title, "url": SITE["url"] + lp(path), "inLanguage": LANGS[I.code]["html"]})
        paths.append(render("pages.html", path, {"kind": kind, "h1": h1, "lede": lede, "title": title + " | " + SITE["name"], "description": desc,
                                                  "section": kind, "jsonld": ld}))
    if I.code == "en":
        paths += build_guides()
        paths += build_for_sale()
        paths += build_reports()
        paths += build_privacy()
    return paths


# ---------- guides (English only): long-form answers built from this week's data ----------
GUIDE_LIST = [
    ("how-to-buy-a-golf-membership-in-singapore", "Golf membership in Singapore: prices and how to buy"),
    ("philippine-golf-club-shares-explained", "Philippine golf club shares explained"),
    ("golf-membership-costs-southeast-asia", "Golf membership costs across Southeast Asia compared"),
]


def _link(path, text):
    return f'<a href="{path}">{text}</a>'


def _src_link(sid):
    s = MARKET["sources"][sid]
    return f'<a href="{s["url"]}" rel="nofollow noopener">{s["publisher"]}</a>'


def guide_singapore():
    sg = [c for c in sg_clubs() if c["headline"]]
    fees = [k["transfer_fee"] for c in sg_clubs() for k in c["classes"] if k["transfer_fee"]]
    rows = [[_link(f"/clubs/{c['id']}/", c["name"]), cls_name(c["headline"]), sgd(c["headline"]["indicative"]),
             sgd(c["headline"]["transfer_fee"]) if c["headline"]["transfer_fee"] else "Ask the club",
             f"{c['years_left']} years", sgd(c["headline"]["per_year"]) if c["headline"]["per_year"] else "–"] for c in sg]
    cheapest = min(sg, key=lambda c: c["headline"]["indicative"])
    dearest = max(sg, key=lambda c: c["headline"]["indicative"])
    best_year = min((c for c in sg if c["headline"]["per_year"]), key=lambda c: c["headline"]["per_year"])
    closing = [f"{c['name']} ({', '.join(co['name'] + ' course ' + fmt_date(co['lease_end']) for co in c['closing_courses'])})" for c in sg_clubs() if c["closing_courses"]]
    sicc_f = next((k for k in CLUBS["sicc"]["classes"] if k["uid"].endswith("-F")), None)
    sicc_l = CLUBS["sicc"]["headline"]
    foreign = ""
    if sicc_f and sicc_f.get("indicative") and sicc_l:
        foreign = (f" At SICC this week a local ordinary membership is indicated at {sgd(sicc_l['indicative'])} and a foreign one at {sgd(sicc_f['indicative'])}"
                   + (f", with transfer fees of {sgd(sicc_l['transfer_fee'])} and {sgd(sicc_f['transfer_fee'])}." if sicc_l["transfer_fee"] and sicc_f["transfer_fee"] else "."))
    return {
        "lede": "Most private golf clubs in Singapore sell memberships that can be resold. You buy from an existing member, usually through a membership broker, and the club has to approve you. "
                "Here is the process, what each club costs this week, and the thing many buyers miss: how long the club keeps its land.",
        "answer": f"As of {fmt_date(MARKET['as_of'])}, transferable golf memberships in Singapore run from {sgd(cheapest['headline']['indicative'])} at {cheapest['name']} "
                  f"to {sgd(dearest['headline']['indicative'])} at {dearest['name']}, plus a club transfer fee of {sgd(min(fees))} to {sgd(max(fees))} and a monthly subscription.",
        "sections": [
            {"h": "What each club costs this week", "body": [
                "Indicative prices are the middle of this week's asking prices and brokers' board prices. The price per lease year divides that price by the years the club still holds its land, which is the fairest way to compare a club closing in 2030 with one running to 2040."],
             "table": {"head": ["Club", "Membership", "Indicative price", "Transfer fee", "Lease left", "Per lease year"], "rows": rows},
             "after": [f"On price per lease year, {best_year['name']} is the cheapest this week at {sgd(best_year['headline']['per_year'])}. "
                       + _link("/value/", "Work out the numbers for any club") + "."]},
            {"h": "Step by step", "steps": [
                f"<strong>Set the full budget.</strong> Add the club's transfer fee, which runs from {sgd(min(fees))} to {sgd(max(fees))} at the clubs we track, and the monthly subscription to the price of the membership itself.",
                "<strong>Check how long the club keeps its land.</strong> " + ("Leases ending soon: " + "; ".join(closing) + ". " if closing else "")
                + "A cheaper membership at a closing course can cost more per year of golf. " + _link("/leases/", "See every lease date") + ".",
                "<strong>Compare prices, not adverts.</strong> Asking prices are where a negotiation starts. Look at the indicative price, the range, and brokers' last completed sales on each club page.",
                "<strong>Find a seller.</strong> Most resales go through membership brokers, who publish price boards and handle the paperwork for a fee. Some owners sell through public listings.",
                "<strong>Agree the price and who pays the transfer fee.</strong> Clubs leave this to buyer and seller, so put it in writing. A quoted price may or may not include the fee.",
                "<strong>Apply to the club.</strong> The club approves every transfer and has its own forms and checks. Ask the club or your broker what it needs before you pay a deposit.",
                "<strong>Complete the transfer.</strong> Pay once the club approves, and keep the club's approval letter.",
            ]},
            {"h": "Local or foreign membership", "body": [
                "Several clubs price memberships for Singapore citizens and permanent residents separately from those for foreigners. A foreign membership is a separate class with its own price and transfer fee, and usually costs more." + foreign]},
            {"h": "What the price does not tell you", "body": [
                "The indicative price is built from asking prices and broker boards, not completed sales, so sellers often accept less. Report a sale price if you buy or sell: every reported sale makes the index sharper. "
                + _link("/report-a-sale/", "Report a sale") + "."]},
        ],
        "faqs": [
            {"q": "What is the cheapest golf club membership in Singapore?",
             "a": f"This week the lowest indicative price is {sgd(cheapest['headline']['indicative'])} at {cheapest['name']}. On price per year of lease left, the cheapest is {best_year['name']} at {sgd(best_year['headline']['per_year'])}."},
            {"q": "Do I need a broker to buy a golf membership in Singapore?",
             "a": "No, but most resales go through one. Brokers find sellers, publish price boards and handle the club's paperwork, and charge a fee. Some owners sell through public listings."},
            {"q": "Can a foreigner buy a golf club membership in Singapore?",
             "a": "Yes, at clubs that offer foreign memberships. These are a separate class with their own price and transfer fee, and the club must still approve you."},
        ],
        "related": [("/for-sale/singapore/", "Memberships for sale in Singapore"), ("/clubs/", "All club prices"), ("/value/", "Value a membership"), ("/leases/", "Singapore lease dates")],
    }


def guide_philippines():
    ph = [c for c in MARKET["clubs"] if c["country"] == "PH" and (c["headline"] or c["reference"])]
    rows = []
    for c in ph:
        k = c["headline"] or c["reference"]
        price = k["indicative"] if c["headline"] else k["reference"]["price"]
        when = "This week" if c["headline"] else fmt_month(k["reference"]["posted"])
        src = "Listings" if c["headline"] else MARKET["sources"][k["reference"]["source_id"]]["publisher"].split(" (")[0]
        rows.append([_link(f"/clubs/{c['id']}/", c["name"]), cls_name(k), cash(price, "PHP"), when, src])
    top = max(ph, key=lambda c: price_of(c)[0])

    def path(cid):
        k = CLUBS[cid]["headline"] or CLUBS[cid]["reference"]
        pts = sorted(k["history"], key=lambda e: e["posted"]) if k else []
        by_year = {}
        for e in pts:
            by_year[e["posted"][:4]] = e["price"]
        return ", ".join(f"{y}: {cash(v, 'PHP')}" for y, v in sorted(by_year.items()))
    return {
        "lede": "Philippine golf clubs are owned by their members through proprietary shares. Buying a share is how you get in, but the share alone does not make you a member. "
                "Here is how the market works, what shares cost, and how to buy one.",
        "answer": f"As of {fmt_date(MARKET['as_of'])}, the most expensive Philippine golf club share we track is {top['name']} at about {cash(price_of(top)[0], 'PHP')}. "
                  f"Shares at the clubs we track range down to {cash(min(price_of(c)[0] for c in ph), 'PHP')}.",
        "sections": [
            {"h": "What a club share is", "body": [
                "A proprietary share is a part-ownership of the club, registered with the Securities and Exchange Commission (" + _src_link("sec-ph-issuers-2024") + "). "
                "Shares change hands between owners, usually through licensed club share brokers. Owning a share gives you the right to apply for membership; the club decides whether to accept you.",
                "Supply is fixed, which is why prices at the oldest clubs are so high. Manila Golf, for example, has 600 authorised shares (" + _src_link("philstar-2026-05") + ")."]},
            {"h": "What shares cost", "body": ["Few Philippine shares are advertised publicly, so most prices here are the latest reported by brokers, the press or the club itself, with the month and source shown."],
             "table": {"head": ["Club", "Share", "Price", "As of", "Source"], "rows": rows}},
            {"h": "How prices have moved", "body": [
                "Manila Golf: " + path("manilagolf") + ".", "Wack Wack: " + path("wackwack") + ".",
                "Earlier figures are buyers' bids or reported values rather than completed sales; each club page shows exactly what each figure is."]},
            {"h": "How to buy a share", "steps": [
                "<strong>Pick the club and check its membership rules first.</strong> Ask the club what it needs from new members before you pay for a share.",
                "<strong>Get quotes from licensed club share brokers.</strong> GG&A Club Shares and G&W Club Shares are among the brokers quoted in the press.",
                "<strong>Agree the price and the costs on top.</strong> Transfer fees and taxes are paid on top of the share price; ask the broker and the club for the exact amounts.",
                "<strong>Register the transfer and apply for membership.</strong> The club records the new owner and decides on the membership application.",
            ]},
            {"h": "Where these prices come from", "body": [
                "Prices reported in the press by club share brokers and Leechiu Property Consultants, the quarterly high and low bid prices each club lists in its annual report to the SEC, and public listings. We check the press and the filings every month. "
                + _link("/markets/philippines/", "See every Philippine club") + "."]},
        ],
        "faqs": [
            {"q": "What is the most expensive golf club share in the Philippines?",
             "a": f"Of the clubs we track, {top['name']}, at about {cash(price_of(top)[0], 'PHP')} as last reported."},
            {"q": "Does buying a golf club share make me a member?",
             "a": "No. The share gives you the right to apply. The club still has to accept you as a member."},
            {"q": "Where can I see past Philippine club share prices?",
             "a": "Each club page on Fairway Bourse charts every reported price we have found, with its source. SEC-registered clubs also list quarterly high and low bids in their annual reports."},
        ],
        "related": [("/markets/philippines/", "Philippine club share prices"), ("/clubs/manilagolf/", "Manila Golf"), ("/clubs/wackwack/", "Wack Wack")],
    }


def guide_compare():
    rows, notes = [], []
    for k in MARKET["countries"]:
        rng = country_range(k["code"])
        n = sum(1 for c in MARKET["clubs"] if c["country"] == k["code"] and (c["headline"] or c["reference"]))
        if rng:
            (lo_c, lo), (hi_c, hi) = rng
            rows.append([_link(f"/markets/{k['slug']}/", k["name"]), str(n), f"{cash(lo, k['currency'])} ({lo_c['short']})", f"{cash(hi, k['currency'])} ({hi_c['short']})",
                         f"{sgd(to_sgd(lo, k['currency']))} to {sgd(to_sgd(hi, k['currency']))}"])
        else:
            rows.append([_link(f"/markets/{k['slug']}/", k["name"]), "0", "Not yet published", "", ""])
    priced = [c for c in MARKET["clubs"] if price_of(c)[0]]
    low = min(priced, key=lambda c: to_sgd(price_of(c)[0], c["currency"]))
    high = max(priced, key=lambda c: to_sgd(price_of(c)[0], c["currency"]))
    ratio = to_sgd(price_of(high)[0], high["currency"]) / max(1, to_sgd(price_of(low)[0], low["currency"]))
    about = "" if low["currency"] == "SGD" else f" (about {sgd(to_sgd(price_of(low)[0], low['currency']))})"
    return {
        "lede": f"Singapore, Malaysia and the Philippines have open resale markets, and the dearest membership we track costs about {round(ratio, -1):,.0f} times the cheapest. "
                "Here is what a golf membership costs in each country this week, converted to Singapore dollars, and what you actually buy.",
        "answer": f"As of {fmt_date(MARKET['as_of'])}, the lowest price we track in Southeast Asia is {cash(price_of(low)[0], low['currency'])} at {low['name']}"
                  f"{about}. Singapore's private clubs run into hundreds of thousands of dollars, and the oldest Philippine clubs into the millions.",
        "sections": [
            {"h": "Prices by country", "body": [f"Each price is in the country's own currency, with a Singapore dollar equivalent at this week's exchange rate ({fmt_date(FX.get('date') or MARKET['as_of'])}). Where a club has no live listing, its last reported price is used."],
             "table": {"head": ["Country", "Clubs with prices", "Lowest", "Highest", "In S$"], "rows": rows}},
            {"h": "What you are buying differs", "body": [
                "<strong>Singapore:</strong> " + COUNTRY_TEXT["SG"]["buying"],
                "<strong>Malaysia:</strong> " + COUNTRY_TEXT["MY"]["buying"],
                "<strong>Philippines:</strong> " + COUNTRY_TEXT["PH"]["buying"]]},
            {"h": "Why the gap is so large", "body": [
                "In Singapore, most courses sit on state land leases and several close in 2030, so supply is shrinking. In the Philippines, the oldest clubs have a fixed number of shares that rarely come up for sale. "
                "Malaysian memberships, by contrast, trade at a small fraction of Singapore prices."]},
            {"h": "Thailand, Indonesia and Vietnam", "body": [
                "In these countries most memberships are sold by the clubs themselves, and resale prices are rarely published. We watch the main clubs and add a price as soon as one is reported. "
                + _link("/markets/", "See every country") + "."]},
        ],
        "faqs": [
            {"q": "Where is the cheapest golf membership in Southeast Asia?",
             "a": f"Of the clubs we track, {low['name']} at {cash(price_of(low)[0], low['currency'])} this week. Prices change weekly; the club pages show the latest."},
            {"q": "Are golf membership prices in different countries comparable?",
             "a": "Only roughly. What you buy differs (a membership in Singapore and Malaysia, a share in the Philippines), some prices are asking prices and others reported prices, and converted figures move with exchange rates."},
        ],
        "related": [("/markets/", "All countries"), ("/clubs/", "All club prices"), ("/guides/how-to-buy-a-golf-membership-in-singapore/", "Buying in Singapore")],
    }


def build_guides():
    """English-only guides. Returns their paths."""
    out = []
    makers = {"how-to-buy-a-golf-membership-in-singapore": guide_singapore, "philippine-golf-club-shares-explained": guide_philippines,
              "golf-membership-costs-southeast-asia": guide_compare}
    year = AS_OF.year
    cards = []
    for slug, title in GUIDE_LIST:
        g = makers[slug]()
        path = f"/guides/{slug}/"
        full_title = f"{title} ({year})"
        article = {"@context": "https://schema.org", "@type": "Article", "headline": full_title, "description": g["answer"],
                   "dateModified": MARKET["as_of"], "author": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"] + "/"},
                   "publisher": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"] + "/"}, "mainEntityOfPage": SITE["url"] + path}
        ld = [article, crumbs_ld([("Index", "/"), ("Guides", "/guides/"), (title, path)]), faq_ld(g["faqs"])]
        out.append(render("guide.html", path, {"title": full_title + " | " + SITE["name"], "description": g["answer"], "section": "guides",
                                              "kind": "guide", "h1": full_title, "lede": g["lede"], "jsonld": ld, "en_only": True, "og_type": "article"},
                          guide=g, guides=GUIDE_LIST, slug=slug))
        cards.append({"slug": slug, "title": title, "answer": g["answer"]})
    out.append(render("guide.html", "/guides/", {"title": "Golf membership guides | " + SITE["name"],
                                                 "description": "Plain guides to buying golf club memberships and club shares in Singapore, Malaysia and the Philippines, built from this week's prices.",
                                                 "section": "guides", "kind": "index", "h1": "Guides", "lede": "Plain answers to the questions buyers ask most, built from this week's prices.",
                                                 "jsonld": [crumbs_ld([("Index", "/"), ("Guides", "/guides/")])], "en_only": True}, cards=cards))
    return out



# ---------- memberships for sale (English only): every live advert and broker price, by country ----------
FOR_SALE = [("SG", "singapore", "Golf memberships for sale in Singapore"),
            ("MY", "malaysia", "Golf memberships for sale in Malaysia"),
            ("PH", "philippines", "Golf club shares for sale in the Philippines")]


def _e(x):
    return html_escape(str(x), quote=True)


def _live(e):
    return (AS_OF - date.fromisoformat(e["posted"])).days <= MARKET["window_days"]


def for_sale_page(code, slug, h1):
    cur = next(k["currency"] for k in MARKET["countries"] if k["code"] == code)
    clubs = [c for c in MARKET["clubs"] if c["country"] == code and c["has_page"]]
    ads, boards, refs = [], [], []
    for c in clubs:
        for k in c["classes"]:
            for e in k["listings"]:
                if _live(e):
                    ads.append((c, k, e))
            for e in k["quotes"]:
                if e["type"] == "quote" and not e.get("stale"):
                    boards.append((c, k, e))
        r = c["headline"] or c["reference"]
        if r:
            refs.append((c, r))
    ads.sort(key=lambda x: (x[0]["name"], -x[2]["price"]))
    boards.sort(key=lambda x: (x[0]["name"], -x[2]["price"]))
    word = "share" if code == "PH" else "membership"
    club_link = lambda c: _link(f"/clubs/{c['id']}/", _e(c["name"]))
    sections = []
    prices = [e["price"] for _, _, e in ads] + [e["price"] for _, _, e in boards]
    n_clubs = len({c["id"] for c, _, _ in ads} | {c["id"] for c, _, _ in boards})
    where = "the Philippines" if code == "PH" else country_name(code)
    rng = country_range(code)
    if prices:
        answer = (f"As of {fmt_date(MARKET['as_of'])}, {len(ads)} {word}s are advertised for sale"
                  + (f" and {len({e['source_id'] for _, _, e in boards})} brokers publish prices" if boards else "")
                  + f" across {n_clubs} clubs in {where}."
                  + (f" Going prices run from {cash(rng[0][1], cur)} at {rng[0][0]['name']} to {cash(rng[1][1], cur)} at {rng[1][0]['name']}, before the club's transfer fee." if rng else ""))
    else:
        priced = [(c, r) for c, r in refs]
        lo = min(priced, key=lambda x: (x[1].get("indicative") or x[1]["reference"]["price"]))
        hi = max(priced, key=lambda x: (x[1].get("indicative") or x[1]["reference"]["price"]))
        pv = lambda r: r.get("indicative") or r["reference"]["price"]
        answer = (f"No {word}s are advertised publicly in {where} this week; they change hands through licensed club share brokers. "
                  f"The latest reported prices run from {cash(pv(lo[1]), cur)} at {lo[0]['name']} to {cash(pv(hi[1]), cur)} at {hi[0]['name']}.")
    if ads:
        rows = [[club_link(c), _e(cls_name(k)) if k else "Not stated", cash(e["price"], cur), fmt_date(e["posted"]),
                 f'<a href="{_e(e["source_url"])}" rel="nofollow noopener">{_e(MARKET["sources"][e["source_id"]]["publisher"])}</a>'
                 if re.match(r"https?://", e.get("source_url") or "") else _e(MARKET["sources"][e["source_id"]]["publisher"])]
                for c, k, e in ads]
        sections.append({"h": f"Every {word} advertised for sale", "body": [
            f"Public adverts from the last six months, highest asking price first for each club. Asking prices are where a negotiation starts; "
            f"each club page shows the indicative price, the range and the last completed sales."],
            "table": {"head": ["Club", "Membership", "Asking", "Posted", "Advert"], "rows": rows}})
    if boards:
        rows = [[club_link(c), _e(cls_name(k)), cash(e["price"], cur), fmt_date(e["posted"]),
                 _src_link(e["source_id"]) + (" (seller asking)" if "Seller asking" in (e.get("detail") or "") else "")] for c, k, e in boards]
        sections.append({"h": "Brokers' prices this week", "body": [
            "Membership brokers publish the price they would sell at, or a seller's asking price they hold. Each broker counts once in the indicative price."],
            "table": {"head": ["Club", "Membership", "Broker price", "Board date", "Broker"], "rows": rows}})
    if not ads and not boards and refs:
        rows = []
        for c, r in refs:
            if r.get("indicative"):
                rows.append([club_link(c), _e(cls_name(r)), cash(r["indicative"], cur), "Indicative price this week"])
            else:
                rows.append([club_link(c), _e(cls_name(r)), cash(r["reference"]["price"], cur), _e(reference_text(r))])
        sections.append({"h": f"Latest {word} prices by club", "body": [
            "Philippine club shares trade through licensed brokers, who rarely advertise in public. These are the latest prices reported by brokers, the press and the clubs' own filings."],
            "table": {"head": ["Club", "Share", "Price", "What it is"], "rows": rows}})
    if code == "SG":
        steps = [
            "<strong>Check the lease.</strong> Keppel, Orchid, Warren and SICC's Bukit course close at the end of 2030. A cheap membership at a closing course can cost more per year of golf. " + _link("/leases/", "See every lease date") + ".",
            "<strong>Compare the advert with the indicative price</strong> on the club page, and with brokers' last completed sales.",
            "<strong>Agree who pays the transfer fee</strong> and put it in writing. Clubs leave it to buyer and seller.",
            "<strong>Apply to the club.</strong> Every transfer needs the club's approval before you pay in full.",
            _link("/guides/how-to-buy-a-golf-membership-in-singapore/", "The full guide to buying in Singapore") + "."]
    elif code == "MY":
        steps = ["<strong>Read the advert closely.</strong> Malaysian adverts often leave out whether the transfer fee is included, and family and single memberships are priced differently.",
                 "<strong>Ask the club for its transfer fee and rules</strong> before you agree a price. The club approves every buyer.",
                 "<strong>Compare with the indicative price</strong> on the club page and the range of recent adverts.",
                 "<strong>Pay only once the club has approved the transfer.</strong>"]
    else:
        steps = ["<strong>Use a licensed club share broker.</strong> Shares change hands through brokers, who check the share's papers and handle the transfer.",
                 "<strong>Budget for transfer fees and taxes</strong> on top of the share price.",
                 "<strong>Remember the club must still accept you.</strong> Owning a share gives you the right to apply for membership.",
                 _link("/guides/philippine-golf-club-shares-explained/", "Philippine club shares explained") + "."]
    sections.append({"h": "Before you buy", "steps": steps})
    sections.append({"h": f"Selling a {word}?", "body": [
        "Tell us what you have and we'll tell you what it could sell for this week, then introduce you to brokers who cover your club. It costs you nothing to ask."], "sell": True})
    faqs = [
        {"q": f"Where can I buy a golf {word} in {where}?",
         "a": (f"From an existing owner, through a public advert or a membership broker. This page lists every advert and broker price we have on record this week." if code != "PH"
               else "From an existing shareholder, usually through a licensed club share broker. The club must then accept you as a member.")},
        {"q": "Are asking prices negotiable?",
         "a": "Usually. Asking prices are where a negotiation starts, and completed sales are often lower. Compare an advert with the indicative price and the last completed sales on the club page."},
        {"q": "Who pays the transfer fee?",
         "a": "Buyer and seller agree it between them, and an advert may or may not include it. Put it in writing before you pay a deposit."},
    ]
    title = f"{h1} ({fmt_month(AS_OF)})"
    if ads:
        title += f": {len(ads)} listed"
    return {"lede": f"Every {word} advertised for sale and every broker price we have on record this week, with links to the original adverts. Updated every Monday.",
            "answer": answer, "sections": sections, "faqs": faqs, "title": title,
            "crumbs": [("For sale", "/for-sale/")], "sell_clubs": clubs,
            "related": [(f"/markets/{slug}/", f"{country_name(code)} prices by club"), ("/value/", "Value a membership")] + [(f"/for-sale/{s2}/", h2) for c2, s2, h2 in FOR_SALE if c2 != code]}


def _page_ld(title, desc, path, faqs, crumbs):
    article = {"@context": "https://schema.org", "@type": "Article", "headline": title, "description": desc,
               "dateModified": MARKET["as_of"], "author": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"] + "/"},
               "publisher": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"] + "/"}, "mainEntityOfPage": SITE["url"] + path}
    return [article, crumbs_ld(crumbs), faq_ld(faqs)]


def build_for_sale():
    out, cards = [], []
    for code, slug, h1 in FOR_SALE:
        g = for_sale_page(code, slug, h1)
        path = f"/for-sale/{slug}/"
        out.append(render("guide.html", path, {"title": g["title"] + " | " + SITE["name"], "description": g["answer"], "section": "for-sale",
                                              "kind": "guide", "h1": h1, "lede": g["lede"], "en_only": True,
                                              "jsonld": _page_ld(h1, g["answer"], path, g["faqs"], [("Index", "/"), ("For sale", "/for-sale/"), (h1, path)])},
                          guide=g, guides=[], slug=slug))
        cards.append({"path": path, "title": h1, "answer": g["answer"]})
    out.append(render("guide.html", "/for-sale/", {"title": "Golf memberships and club shares for sale in Southeast Asia | " + SITE["name"],
                                                   "description": "Every golf membership and club share advertised for sale in Singapore, Malaysia and the Philippines, with brokers' prices, updated every Monday.",
                                                   "section": "for-sale", "kind": "index", "h1": "Memberships for sale",
                                                   "lede": "Every advert and broker price we have on record this week, by country.",
                                                   "jsonld": [crumbs_ld([("Index", "/"), ("For sale", "/for-sale/")])], "en_only": True},
                      cards=cards, index_label="For sale"))
    return out


# ---------- monthly market report (English only). Each month's report is kept once the month is over ----------
REPORTS = ROOT / "data" / "reports"


def report_now():
    month = AS_OF.strftime("%Y-%m")
    label = AS_OF.strftime("%B %Y")
    rows_by_country, movers, closing = {}, [], []
    total_ads = 0
    for k in MARKET["countries"]:
        code, cur = k["code"], k["currency"]
        cc = [c for c in MARKET["clubs"] if c["country"] == code and c["has_page"]]
        rows = []
        for c in cc:
            h = c["headline"]
            if h:
                vp = h.get("vs_prior")
                rows.append([_link(f"/clubs/{c['id']}/", _e(c["name"])), _e(cls_name(h)), cash(h["indicative"], cur),
                             (f"{vp['pct']:+.1f}% vs last sale" if vp else "–"), str(c["ask_count"])])
                if vp:
                    movers.append((vp["pct"], c, h, cur))
            elif c["reference"]:
                r = c["reference"]
                rows.append([_link(f"/clubs/{c['id']}/", _e(c["name"])), _e(cls_name(r)), cash(r["reference"]["price"], cur),
                             f"Last reported {fmt_month(r['reference']['posted'])}", str(c["ask_count"])])
            total_ads += c["ask_count"]
            for co in c["closing_courses"]:
                closing.append(f"{_e(c['name'])}: {_e(co['name'])} course, {fmt_date(co['lease_end'])}")
        if rows:
            rows_by_country[k["name"]] = rows
    up = sorted([m for m in movers if m[0] > 0], key=lambda m: -m[0])[:3]
    down = sorted([m for m in movers if m[0] < 0], key=lambda m: m[0])[:3]
    sicc = CLUBS["sicc"]["headline"]
    sg_rng = country_range("SG")
    answer = (f"In {label}, {MARKET['ask_count']} adverts and {MARKET['broker_count']} brokers' price boards fed the index across {sum(len(r) for r in rows_by_country.values())} clubs. "
              + (f"Singapore ran from {cash(sg_rng[0][1], 'SGD')} at {sg_rng[0][0]['name']} to {cash(sg_rng[1][1], 'SGD')} at {sg_rng[1][0]['name']}" if sg_rng else "")
              + (f", with SICC's local ordinary membership at {cash(sicc['indicative'], 'SGD')}." if sicc else "."))
    sections = []
    def mv(m):
        pct, c, h, cur = m
        link = _link("/clubs/" + c["id"] + "/", _e(c["name"]))
        return f"{link} {_e(cls_name(h))}: {cash(h['indicative'], cur)}, {pct:+.1f}% against its last completed sale"
    if up or down:
        sections.append({"h": "Where prices stand against the last completed sale", "body": [
            "The indicative price is the middle of current asking prices and broker boards. Comparing it with the club's last completed sale shows which way sellers are leaning."]
            + (["<strong>Asking above the last sale:</strong> " + "; ".join(mv(m) for m in up) + "."] if up else [])
            + (["<strong>Asking below the last sale:</strong> " + "; ".join(mv(m) for m in down) + "."] if down else [])})
    for country, rows in rows_by_country.items():
        sections.append({"h": f"{country}", "table": {"head": ["Club", "Membership", "Price", "Against last sale", "Adverts"], "rows": rows}})
    if closing:
        sections.append({"h": "Lease watch", "body": ["Courses whose land lease ends soon, which weighs on what their memberships are worth: " + "; ".join(closing) + ". " + _link("/leases/", "Every lease date") + "."]})
    sections.append({"h": "Using these figures", "body": [
        f"Journalists and researchers are welcome to quote any figure with credit to Fairway Bourse and a link to this report. "
        f"Every number links to a club page, where each price shows its source and date. For a price history or a custom cut of the data, {_link('/data/', 'ask us')}."]})
    return {"month": month, "label": label, "as_of": MARKET["as_of"],
            "title": f"Golf membership market report, {label}",
            "lede": f"What golf memberships and club shares were asking across Southeast Asia in {label}, from the Fairway Bourse index. Figures as of {fmt_date(MARKET['as_of'])}.",
            "answer": answer, "sections": sections, "faqs": [], "related": [("/for-sale/", "Memberships for sale"), ("/clubs/", "Every club's prices"), ("/data/", "Data requests")]}


def build_reports():
    REPORTS.mkdir(parents=True, exist_ok=True)
    now = report_now()
    (REPORTS / f"{now['month']}.json").write_text(json.dumps(now, ensure_ascii=False, indent=1) + "\n")
    out, cards = [], []
    for f in sorted(REPORTS.glob("*.json"), reverse=True):
        g = json.loads(f.read_text())
        path = f"/reports/{g['month']}/"
        crumbs = [("Index", "/"), ("Reports", "/reports/"), (g["label"], path)]
        g["crumbs"] = [("Reports", "/reports/")]
        out.append(render("guide.html", path, {"title": g["title"] + " | " + SITE["name"], "description": g["answer"], "section": "reports", "kind": "guide",
                                              "h1": g["title"], "lede": g["lede"], "en_only": True, "og_type": "article",
                                              "jsonld": _page_ld(g["title"], g["answer"], path, [], crumbs)[:2]},
                          guide=g, guides=[], slug=g["month"]))
        cards.append({"path": path, "title": g["title"], "answer": g["answer"]})
    out.append(render("guide.html", "/reports/", {"title": "Monthly golf membership market reports | " + SITE["name"],
                                                  "description": "Monthly reports on golf membership and club share prices in Singapore, Malaysia and the Philippines, from the Fairway Bourse index.",
                                                  "section": "reports", "kind": "index", "h1": "Market reports",
                                                  "lede": "A monthly snapshot of the index, free to quote with credit.",
                                                  "jsonld": [crumbs_ld([("Index", "/"), ("Reports", "/reports/")])], "en_only": True},
                      cards=cards, index_label="Reports"))
    return out


def build_privacy():
    """English-only privacy notice for the forms (Singapore PDPA style: purpose, consent, access, withdrawal)."""
    email = SITE.get("contact_email") or "support@fairwaybourse.com"
    g = {"lede": "What we collect through the forms on this site, why, who sees it, and how to have it changed or deleted.",
         "answer": f"We only collect what you type into a form. We use it to reply to you, send the price alerts you ask for and, only if you tick the box, introduce you to up to three membership brokers. Write to {email} to see, correct or delete your details at any time.",
         "crumbs": [], "faqs": [],
         "sections": [
             {"h": "What we collect", "body": ["Only what you enter in a form: your email address, and where the form asks for them your name, phone number, firm, the club and membership you own or want to sell, a price, and your message. We also note which page the form was on and its language. The site sets no advertising or tracking cookies; your language, currency and theme choices are kept in your own browser."]},
             {"h": "Why we use it", "steps": [
                 "<strong>To reply to you</strong> when you send a message, claim a broker profile or report a sale.",
                 "<strong>To send price alerts</strong> for a membership you ask us to track. Email us at any time to stop them.",
                 "<strong>To introduce you to membership brokers</strong> when you ask for a valuation or to sell, and only if you tick the consent box. We pass your name, contact details and membership to no more than three brokers who cover your club. They may pay us a referral fee if a sale goes through; you pay us nothing.",
                 "<strong>To check reported sale prices</strong> before they go into the index. Names and membership numbers are never published."]},
             {"h": "Who handles it", "body": [
                 "Form entries are stored with Supabase and emails are sent through Resend, both acting on our behalf. Brokers receive your details only as described above. We never sell your details or add you to any other list."]},
             {"h": "How long we keep it", "body": [
                 "As long as we need it for the reason you gave it, and no longer than two years after our last contact with you, unless you ask us to delete it sooner."]},
             {"h": "Your choices", "body": [
                 f"You can ask to see the details we hold about you, correct them, withdraw your consent to broker introductions, or have them deleted. Email <a href=\"mailto:{email}\">{email}</a> and we will act within 30 days. If you withdraw consent after an introduction, we will ask the brokers to stop contacting you."]},
             {"h": "Contact", "body": [
                 f"Questions about this notice or your data go to our data protection contact at <a href=\"mailto:{email}\">{email}</a>."]},
         ],
         "related": [("/contact/", "Contact us"), ("/method/", "How we measure")]}
    path = "/privacy/"
    return [render("guide.html", path, {"title": "Privacy notice | " + SITE["name"], "description": g["answer"], "section": "privacy", "kind": "guide",
                                        "h1": "Privacy notice", "lede": g["lede"], "en_only": True,
                                        "jsonld": [crumbs_ld([("Index", "/"), ("Privacy notice", path)])]},
                   guide={**g, "as_of": "2026-12-13", "no_meta": True}, guides=[], slug="privacy")]

def write_email_lookup():
    """Club and membership names for the confirmation emails (api/notify/_clubs.json)."""
    reg = json.loads((ROOT / "data" / "registry.json").read_text())
    out = {"clubs": {c["id"]: {"name": c["name"], "short": c.get("short") or c["name"], "country": c["country"]} for c in reg["clubs"]},
           "classes": {k["uid"]: {"club": c["id"], "name": k["name"]} for c in reg["clubs"] for k in c.get("classes", [])}}
    # The confirmation email only ever shows these fixed, translated words, never text a visitor typed,
    # so the forms can't be used to send someone else a message through our domain.
    options = {
        "topic": {"general": "A general question", "buying": "Buying a membership", "selling": "Selling a membership",
                  "correction": "Something on the site is wrong", "broker": "I'm a broker", "club": "I represent a club",
                  "data": "Using the data", "press": "Press", "partnership": "Partnership or investment"},
        "includes_transfer_fee": {"true": "Yes", "false": "No", "unknown": "Not sure"},
        "role": {"seller": "Seller", "buyer": "Buyer", "broker": "Broker"},
        "intent": {"tracking": "No, just tracking", "12m": "Maybe in the next year", "3m": "Yes, within three months"},
    }
    out["labels"], out["class_names"] = {}, {}
    for code in LANGS:
        I.use(code)
        out["labels"][code] = {f: {v: t(s) for v, s in vals.items()} for f, vals in options.items()}
        out["class_names"][code] = {uid: t(k["name"]) for uid, k in out["classes"].items()}
    I.use("en")
    (ROOT / "api" / "notify" / "_clubs.json").write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=0) + "\n")


def check_csp():
    """The Content-Security-Policy in vercel.json allows one inline script by its hash. Fail the build if they drift apart."""
    import base64, hashlib
    base = (ROOT / "templates" / "base.html").read_text()
    inline = [m for m in re.findall(r"<script(?: type=\"speculationrules\")?>(.*?)</script>", base, re.S)]
    csp = next(h["value"] for r in json.loads((ROOT / "vercel.json").read_text())["headers"] for h in r["headers"] if h["key"] == "Content-Security-Policy")
    for code in inline:
        digest = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
        if f"'sha256-{digest}'" not in csp:
            raise SystemExit(f"Inline script in base.html is not allowed by the CSP in vercel.json. Add 'sha256-{digest}' to script-src.")


def main():
    check_csp()
    write_email_lookup()
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static", ignore=shutil.ignore_patterns("archivo*", "brygada*"))
    css = (OUT / "static/css/site.css").read_text().replace("__WAVE_URI__", wave_band_data_uri("#A9CDBF", 0.22))
    (OUT / "static/css/site.css").write_text(css)

    paths = []
    for code in LANGS:
        paths += build_language(code)
    I.use("en")
    write_seo_files(paths)
    write_chat_context()
    missing = I.missing()
    gaps = {k: len(v) for k, v in missing.items() if v}
    (ROOT / "translations" / "missing.json").write_text(json.dumps(missing, indent=1, ensure_ascii=False) + "\n")
    print(f"built {len(paths)} pages in {len(LANGS)} languages into {OUT.relative_to(ROOT)}/ (as of {MARKET['as_of']}, preview={PREVIEW})"
          + (f"; untranslated strings: {gaps} (see translations/missing.json)" if gaps else ""))


def _page_text(path: str) -> str:
    """Visible text of a built page's main content, for the assistant's knowledge file."""
    import html as _html
    import re as _re
    raw = (OUT / (path.lstrip("/") + "index.html")).read_text()
    main = raw.split("<main", 1)[1].split(">", 1)[1].split("</main>", 1)[0]
    main = _re.sub(r"(?s)<(script|style|svg|form)\b.*?</\1>", " ", main)
    main = _re.sub(r"<(br|/p|/h[1-6]|/li|/tr|/summary|/details|/div|/dt|/dd)\b[^>]*>", "\n", main)
    text = _html.unescape(_re.sub(r"<[^>]+>", " ", main))
    lines = [" ".join(line.split()) for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def write_chat_context():
    """chat-context.md: everything the site assistant may use. Built from the same data as the pages."""
    base, L = SITE["url"], []
    L += [f"# {SITE['name']}: knowledge for the site assistant", "",
          f"Site: {base}. Data as of {fmt_date(MARKET['as_of'])} (updated every Monday).",
          f"{SITE['name']} tracks prices of transferable golf club memberships and club shares in Southeast Asia: Singapore, Malaysia and the Philippines have weekly prices; "
          "Thailand, Indonesia and Vietnam are watched and get prices as they are reported. It is an independent price guide, not a broker, "
          "not affiliated with any club, and not an offer or a valuation for lending. Clubs approve every transfer and set their own fees.",
          "Currencies: each club is priced in its own country's currency (S$ Singapore dollars, RM Malaysian ringgit, ₱ Philippine pesos, ฿ baht, Rp rupiah, ₫ dong). "
          "When asked to compare across countries, give each figure in its own currency and say that conversions move with exchange rates.",
          f"Contact: the contact form at {base}/contact/ (a person reads every message)" + (f", or email {SITE['contact_email']}" if SITE['contact_email'] else "") + ". Use it for enquiries about buying, selling, listing, data use, corrections, press or partnerships.",
          "The site is also available in Malay (/ms/), Indonesian (/id/), Thai (/th/), Vietnamese (/vi/), Chinese (/zh/), Japanese (/ja/) and Korean (/ko/), and prices can be shown in other currencies, converted at the week's exchange rate.", "",
          "Key pages: " + "; ".join(f"{n}: {base}{p}" for n, p in [("Home and price board", "/"), ("Countries", "/markets/"), ("All clubs", "/clubs/"), ("Value a membership", "/value/"),
                                                                    ("Singapore lease expiry dates", "/leases/"), ("How we measure", "/method/"), ("Report a sale", "/report-a-sale/"),
                                                                    ("For brokers", "/brokers/"), ("Data requests", "/data/"), ("Contact us", "/contact/"),
                                                                    ("Memberships for sale", "/for-sale/"), ("Sell your membership (free valuation and broker introductions, on every club page)", "/clubs/"),
                                                                    ("Monthly market report", "/reports/")]), "",
          "## Glossary", "",
          "- Indicative price: the median (middle value) of asking prices from individual listings in the last six months plus each broker's current board price (each broker counts once). Not a sold price.",
          "- Last reported price: for a club with no live listing, the most recent price reported by a broker, the press or the club's own filing in the last 18 months. Not an indicative price; always say who reported it and when.",
          "- Asking price: what a seller is asking in an advert.",
          "- Broker's current price: the price a membership broker publishes on its price board.",
          "- Last done / last completed sale: the most recent sale price a broker reports.",
          "- Transfer fee: the fee the club charges when a membership changes hands. Who pays it is agreed between buyer and seller.",
          "- Club share (Philippines): a proprietary share in the club, registered with the SEC. Owning one gives the right to apply for membership; the club must still accept the buyer.",
          "- Lease left (Singapore only): years until the club's land lease ends. Price per lease year = indicative price divided by years of lease left.", ""]
    for k in MARKET["countries"]:
        code = k["code"]
        L += [f"## {k['name']} ({k['currency']})", "", COUNTRY_TEXT[code]["lede"], f"Country page: {base}/markets/{k['slug']}/", ""]
        for c in MARKET["clubs"]:
            if c["country"] != code:
                continue
            h, r = c["headline"], c["reference"]
            if h:
                price = f"{cash(h['indicative'], c['currency'])} indicative ({h['name'].lower()}; {basis_line(h)})"
            elif r:
                price = f"last reported {cash(r['reference']['price'], c['currency'])} ({r['name'].lower()}; {reference_text(r)})"
            else:
                price = "no price recorded yet (watched)"
            lease = f" Lease: {c['years_left']} years left." if c["has_lease"] else ""
            page = f" Page: {base}/clubs/{c['id']}/" if c["has_page"] else ""
            L.append(f"- {c['name']} ({c.get('city') or k['name']}): {price}.{lease}{page}")
        L += ["", f"### {k['name']} questions", ""] + [f"Q: {f['q']}\nA: {f['a']}" for f in country_faqs(code)] + [""]
    for c in MARKET["clubs"]:
        if not c["has_page"]:
            continue
        cur = c["currency"]
        L += [f"## {c['name']} ({c['short']}), {c['country_name']}", "", f"Page: {base}/clubs/{c['id']}/"]
        if c.get("website"):
            L.append(f"Club website: {c['website']}")
        for co in c["courses"]:
            L.append(f"- {co['name']} course lease ends {fmt_date(co['lease_end'])}: {co['status']}.")
        if c["has_lease"]:
            L.append(f"- Years of lease left (longest course): {c['years_left']}.")
        for n in c["notes"]:
            L.append(f"- Note: {n['text']} (source: {MARKET['sources'][n['source']]['title']})")
        for k in c["classes"]:
            L += ["", f"### {c['short']} {k['name']} (id {k['uid']})"]
            if k["indicative"]:
                L.append(f"- Indicative price: {cash(k['indicative'], cur)}. {basis_line(k)}.")
            elif k["reference"]:
                L.append(f"- No indicative price. Last reported price: {cash(k['reference']['price'], cur)}, {reference_text(k)} ({k['reference'].get('detail') or ''}).")
            else:
                ls = k.get("last_seen")
                L.append("- No indicative price: nothing counted in the window." + (f" Last price seen {cash(ls['price'], cur)} on {fmt_date(ls['posted'])}." if ls else ""))
            if last_sale_text(k):
                L.append(f"- {last_sale_text(k)}.")
            if k.get("vs_prior"):
                v = k["vs_prior"]
                L.append(f"- Change: {v['pct']:+}% against the {'last sale' if v['type'] == 'sale' else 'report'} of {cash(v['price'], cur)} on {fmt_date(v['posted'])}.")
            L.append(f"- Transfer fee: {cash(k['transfer_fee'], cur) if k['transfer_fee'] else 'not published; ask the club'}. "
                     f"Monthly fee: {(SYMBOL[cur] + format(k['subscription'], ',.2f')) if k['subscription'] else 'not published; ask the club'}."
                     + (f" Price per lease year: {cash(k['per_year'], cur) if k['per_year'] else 'n/a'}." if c["has_lease"] else ""))
            for q in k["quotes"]:
                L.append(f"- Broker price: {cash(q['price'], cur)} from {MARKET['sources'][q['source_id']]['publisher']}, board dated {fmt_date(q['posted'])}"
                         + (" (transfer fee included)" if q.get("includes_transfer_fee") else "") + (" (too old to count)" if q["stale"] else "") + ".")
            for e in k["listings"][:12]:
                old = (AS_OF - date.fromisoformat(e["posted"])).days > MARKET["window_days"]
                L.append(f"- Listing: asking {cash(e['price'], cur)}, posted {fmt_date(e['posted'])} on {MARKET['sources'][e['source_id']]['publisher']}"
                         + (" (older than six months, not counted)" if old else "") + ".")
            yearly = [e for e in k["history"] if e["source_id"] == "teeup-history"]
            if yearly:
                L.append("- Yearly prices (Tee Up Marketing, local individual, transfer fee included): "
                         + ", ".join(f"{e['posted'][:4]} {sgd_short(e['price'])}" for e in yearly) + ".")
            for e in k["history"]:
                if e["source_id"] != "teeup-history":
                    L.append(f"- {'Sale' if e['type'] == 'sale' else 'Reported'}: {cash(e['price'], cur)} on {fmt_date(e['posted'])} ({MARKET['sources'][e['source_id']]['publisher']}"
                             + (f"; {e['detail']}" if e.get("detail") else "") + ").")
        unc = c["unclassified"]
        if unc:
            L.append(f"- Also {len(unc)} listing(s) that don't state the membership type or aren't golf sales, so they are not counted.")
        L += ["", f"### {c['short']} questions", ""] + [f"Q: {f['q']}\nA: {f['a']}" for f in club_faqs(c)] + [""]
    L += ["## General questions", ""] + [f"Q: {f['q']}\nA: {f['a']}" for f in home_faqs()] + [""]
    for name, path in [("How we measure", "/method/"), ("Singapore lease expiry dates", "/leases/"), ("Report a sale", "/report-a-sale/"),
                       ("For brokers", "/brokers/"), ("Data requests", "/data/"), ("Value a membership", "/value/"), ("Contact us", "/contact/"),
                       ("Memberships for sale in Singapore", "/for-sale/singapore/"), ("Memberships for sale in Malaysia", "/for-sale/malaysia/"),
                       ("Club shares for sale in the Philippines", "/for-sale/philippines/")]:
        L += [f"## Page: {name} ({base}{path})", "", _page_text(path), ""]
    L += ["## Sources", ""] + [f"- {s['title']}: {s['url']}" for s in MARKET["sources"].values()]
    (OUT / "chat-context.md").write_text("\n".join(L) + "\n")
    # the same facts for AI crawlers that read llms-full.txt
    (OUT / "llms-full.txt").write_text("\n".join(L).replace("# " + SITE["name"] + ": knowledge for the site assistant", "# " + SITE["name"] + ": full reference") + "\n")


def write_seo_files(paths):
    base = SITE["url"]
    urls = "".join(f"<url><loc>{base}{p}</loc><lastmod>{MARKET['as_of']}</lastmod><changefreq>weekly</changefreq></url>" for p in paths)
    (OUT / "sitemap.xml").write_text(f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>')
    bots = ["Googlebot", "Bingbot", "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
            "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot", "Applebot-Extended", "DuckDuckBot", "CCBot"]
    robots = "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots) + "User-agent: *\nAllow: /\n\n" + f"Sitemap: {base}/sitemap.xml\n"
    (OUT / "robots.txt").write_text(robots)
    (OUT / f"{SITE['indexnow_key']}.txt").write_text(SITE["indexnow_key"])
    (OUT / "favicon.svg").write_text(rosette_svg("FAIRWAY-BOURSE-SEAL", "#1D5446", None, "rosette", "lite").replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1))
    lines = [f"# {SITE['name']}", "",
             f"> Weekly golf club membership and club share prices for Singapore, Malaysia and the Philippines, with Thailand, Indonesia and Vietnam watched. Transfer fees, Singapore land lease dates and the source of every figure. Updated every Monday. Last update: {fmt_date(MARKET['as_of'])}.",
             "", "Indicative prices are medians of public asking prices posted in the last six months and brokers' current board prices (each broker counts once). Where a club has no live listing, its last reported price (broker, press or the club's own SEC filing) is shown and labelled as such. Each club is priced in its own currency. Every figure on the site links to its source.", ""]
    for k in MARKET["countries"]:
        lines += [f"## {k['name']} ({k['currency']})", "", f"Country page: {base}/markets/{k['slug']}/", ""]
        for c in MARKET["clubs"]:
            if c["country"] != k["code"] or not c["has_page"]:
                continue
            h, r = c["headline"], c["reference"]
            if h:
                price = f"{cash(h['indicative'], c['currency'])} indicative ({h['name'].lower()}; {basis_line(h)[0].lower() + basis_line(h)[1:]})"
                if last_sale_text(h):
                    price += f". {last_sale_text(h)}"
            elif r:
                price = f"last reported {cash(r['reference']['price'], c['currency'])} ({reference_text(r)})"
            else:
                price = "no recent price"
            lease = (" Lease: " + "; ".join(f"{co['name']} to {co['lease_end']}" for co in c["courses"]) + ".") if c["has_lease"] else ""
            lines.append(f"- [{c['name']}]({base}/clubs/{c['id']}/): {price}.{lease}")
        lines.append("")
    lines += ["## Key pages", "",
              f"- [Countries]({base}/markets/): how each market works",
              f"- [Value a membership]({base}/value/): price, transfer fee, lease left, price per lease year",
              f"- [Golf course lease expiry dates]({base}/leases/): which Singapore courses close and when",
              f"- [Method]({base}/method/): how prices are measured and checked",
              f"- [Data requests]({base}/data/): price histories for press and research, on request", "",
              "## Languages", "",
              f"Every page is also available in Malay ({base}/ms/), Indonesian ({base}/id/), Thai ({base}/th/), Vietnamese ({base}/vi/), Chinese ({base}/zh/), Japanese ({base}/ja/) and Korean ({base}/ko/). Prices are recorded in each club's local currency."]
    (OUT / "llms.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
