"""Builds the static site, once per language.

    python build.py                 # production build into dist/ (clean URLs)
    python build.py --preview       # self-contained preview into preview/ (relative links)
    BUILD_DATE=2026-11-30 python build.py

English pages live at the root, other languages under /zh/, /ja/, /ko/.
Pages are plain HTML so search engines and AI crawlers read every figure
without running JavaScript.
"""
from __future__ import annotations

import csv
import io
import json
import os
import posixpath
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
from market import build_market  # noqa: E402

PREVIEW = "--preview" in sys.argv
OUT = ROOT / ("preview" if PREVIEW else "dist")
SITE = json.loads((ROOT / "site.json").read_text())
AS_OF = date.fromisoformat(os.environ.get("BUILD_DATE", date.today().isoformat()))
MARKET = build_market(AS_OF)
CLUBS = {c["id"]: c for c in MARKET["clubs"]}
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
                 q=n_("{count} broker price", "{count} broker prices", q), lo=sgd(k["low"]), hi=sgd(k["high"]))
    what = n_("{count} listing", "{count} listings", a) if a else n_("{count} broker price", "{count} broker prices", q)
    return t("Median of {what}, {lo} to {hi}", what=what, lo=sgd(k["low"]), hi=sgd(k["high"]))


def last_sale_text(k):
    ls = k.get("last_sale")
    if not ls:
        return None
    return t("Last done {price}: {broker}, {date}", price=sgd(ls["price"]), broker=MARKET["sources"][ls["source_id"]]["publisher"], date=fmt_date(ls["posted"]))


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
env.globals.update(sgd_short=sgd_short, fmt_date=fmt_date, fmt_month=fmt_month, fmt_year=fmt_year, year_frac=year_frac,
                   site=SITE, market=MARKET, t=t, tm=tm, n_=n_, I=I, LANGS=LANGS, cls_name=cls_name, status=status,
                   basis_short=basis_short, basis_line=basis_line, last_sale_text=last_sale_text, vs_prior_text=vs_prior_text,
                   lease_pill_text=lease_pill_text)

# ---------- shared visuals ----------
ROSETTES_SMALL = {c["id"]: rosette_svg((c["headline"] or c["classes"][0])["uid"], "currentColor", 40, "rosette rosette-sm", "lite")
                  for c in MARKET["clubs"]}
SEAL = rosette_svg("FAIRWAY-BOURSE-SEAL", "currentColor", None, "rosette rosette-seal", "full", "Fairway Bourse seal")
MARK = rosette_svg("FAIRWAY-BOURSE-SEAL", "currentColor", 26, "rosette rosette-mark", "lite")

# Words the browser script needs, sent to each page in that page's language.
JS_KEYS = [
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
    "Showing prices in {cur}, converted from Singapore dollars at this week's rate ({date}). Memberships are bought and sold in S$.",
    "Show S$",
]


def tool_data():
    data = {"as_of": MARKET["as_of"], "clubs": []}
    for c in MARKET["clubs"]:
        data["clubs"].append({
            "id": c["id"], "name": c["name"], "short": c["short"], "years_left": c["years_left"],
            "url_path": lp(f"/clubs/{c['id']}/"),
            "classes": [{"uid": k["uid"], "name": cls_name(k), "indicative": k["indicative"], "low": k.get("low"),
                         "high": k.get("high"), "counted": k["counted"], "transfer_fee": k["transfer_fee"], "basis_line": basis_line(k),
                         "per_year": k["per_year"], "last_seen": k.get("last_seen")} for k in c["classes"]],
        })
    return data


def headline(cid):
    h = CLUBS[cid]["headline"]
    return h["indicative"] if h else None


# ---------- FAQs ----------
def home_faqs():
    priced = [c for c in MARKET["clubs"] if c["headline"]]
    fees = [k["transfer_fee"] for c in MARKET["clubs"] for k in c["classes"] if k["transfer_fee"]]
    if priced:
        lo = min(priced, key=lambda c: c["headline"]["indicative"])
        hi = max(priced, key=lambda c: c["headline"]["indicative"])
        cost = t("As of {date}, indicative prices run from {lo} at {lo_club} to {hi} at {hi_club}.", date=fmt_date(MARKET["as_of"]),
                 lo=sgd(lo["headline"]["indicative"]), lo_club=lo["name"], hi=sgd(hi["headline"]["indicative"]), hi_club=hi["name"])
    else:
        cost = t("This week's listings are still being collected.")
    return [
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
         "a": t("Public listings on Carousell, the price boards of three membership brokers (Singolf Services, Tee Up Marketing and Active Golf Services), "
                "Tee Up's yearly price history back to 1990, the clubs' own published fees and transfer records, and government lease announcements. "
                "Every figure links to its source.")},
    ]


def club_faqs(c):
    h = c["headline"]
    out = []
    yr = AS_OF.year
    if h:
        a = t("The indicative price for a {club} {cls} membership is {price} as of {date}.", club=c["short"], cls=cls_name(h).lower() if I.code == "en" else cls_name(h),
              price=sgd(h["indicative"]), date=fmt_date(MARKET["as_of"])) + " " + basis_line(h) + t(".")
        if last_sale_text(h):
            a += " " + last_sale_text(h) + t(".")
        out.append({"q": t("How much is a {club} membership in {year}?", club=c["short"], year=yr), "a": a})
    else:
        ls = c["classes"][0].get("last_seen")
        a = t("No {club} membership has been listed in the last six months.", club=c["short"])
        if ls:
            a += " " + t("The last listing we saw asked {price} in {month}.", price=sgd(ls["price"]), month=fmt_month(ls["posted"]))
        out.append({"q": t("How much is a {club} membership in {year}?", club=c["short"], year=yr), "a": a})
    fee_bits = [f"{cls_name(k)}: {sgd(k['transfer_fee'])}" for k in c["classes"] if k["transfer_fee"]]
    if fee_bits:
        out.append({"q": t("What is the {club} membership transfer fee?", club=c["short"]),
                    "a": t("; ").join(fee_bits) + t(".") + " " + t("Fees change, so confirm with the club before you agree a price.")})
    courses = t("; ").join(t("{course} course to {date} ({status})", course=co["name"], date=fmt_date(co["lease_end"]), status=t(co["status"])) for co in c["courses"])
    out.append({"q": t("When does {club}'s lease end?", club=c["name"]), "a": courses + t(".") + " " + t("Source: Ministry of Law.")})
    if h and h["per_year"]:
        out.append({"q": t("How much does a year of golf at {club} cost?", club=c["short"]),
                    "a": t("At the indicative price of {price} and {years} years of lease left, about {per_year} per year before monthly fees and the transfer fee.",
                           price=sgd(h["indicative"]), years=c["years_left"], per_year=sgd(h["per_year"]))})
    return out


def faq_ld(faqs):
    return {"@context": "https://schema.org", "@type": "FAQPage", "inLanguage": LANGS[I.code]["html"],
            "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}


def crumbs_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE["url"] + lp(p)} for i, (n, p) in enumerate(items)]}


def org_ld():
    ld = {"@context": "https://schema.org", "@type": "Organization", "name": SITE["name"], "url": SITE["url"],
          "logo": SITE["url"] + "/favicon.svg", "areaServed": "SG",
          "contactPoint": {"@type": "ContactPoint", "contactType": "customer support", "url": SITE["url"] + "/contact/",
                           "availableLanguage": [LANGS[c]["name"] for c in LANGS]}}
    if SITE.get("contact_email"):
        ld["email"] = SITE["contact_email"]
    return ld


def site_ld():
    return {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["url"] + lp("/"), "inLanguage": LANGS[I.code]["html"]}


def dataset_ld():
    return {
        "@context": "https://schema.org", "@type": "Dataset",
        "name": t("Singapore golf club membership price index"),
        "description": t("Weekly indicative prices, transfer fees and land lease dates for transferable golf club memberships in Singapore, with the source and date of every figure."),
        "url": SITE["url"] + lp("/data/"), "creator": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"]},
        "license": SITE["data_licence_url"], "isAccessibleForFree": True, "spatialCoverage": "Singapore",
        "temporalCoverage": f"1990-07-01/{MARKET['as_of']}", "dateModified": MARKET["as_of"], "inLanguage": LANGS[I.code]["html"],
        "keywords": ["golf club membership", "Singapore", "membership price", "SICC", "Sentosa Golf Club", "Tanah Merah Country Club", "transfer fee", "golf course lease"],
        "variableMeasured": ["Indicative price (SGD)", "Transfer fee (SGD)", "Monthly subscription (SGD)", "Land lease end date"],
        "distribution": [
            {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": SITE["url"] + "/data/market.json"},
            {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": SITE["url"] + "/data/listings.csv"},
        ],
    }


def history_for(c):
    h = c["headline"]
    if not h or not h["history"]:
        return None, None
    pts = [{"date": e["posted"], "price": e["price"], "kind": "Sold" if e["type"] == "sale" else "Reported"} for e in h["history"]]
    pts.append({"date": MARKET["as_of"], "price": h["indicative"], "kind": "Now"})
    first = min(e["posted"] for e in h["history"])[:4]
    title = t("{cls}, {first} to this week", cls=cls_name(h), first=first)
    return {"points": pts, "ink": c["ink"]}, title


def render(template, path, page, **ctx):
    """path is the English path; the page is written under the current language's prefix."""
    full = lp(path)
    u = make_url(full)
    page = {**page, "path": full, "en_path": path,
            "alternates": [{"hreflang": LANGS[code]["hreflang"], "href": SITE["url"] + LANGS[code]["prefix"] + path, "code": code,
                            "name": LANGS[code]["name"], "link": u(path, code)} for code in LANGS]}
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
    priced = [c for c in MARKET["clubs"] if c["headline"]]
    week_of = AS_OF - timedelta(days=AS_OF.weekday())
    warren, changi = CLUBS["warren"], CLUBS["changi"]
    home_q = home_faqs()
    paths.append(render("home.html", "/", {
        "title": t("Singapore golf membership prices this week") + " | " + SITE["name"],
        "description": t("What SICC, Sentosa, Tanah Merah, Laguna, Seletar, Warren, Orchid, Changi and Keppel memberships are asking this week, with transfer fees and lease expiry dates. Updated every Monday."),
        "section": "home", "jsonld": [org_ld(), site_ld(), dataset_ld(), faq_ld(home_q)],
    }, faqs=home_q, priced_clubs=len(priced), week_of=week_of.isoformat(),
        sicc_ask=headline("sicc"), sicc_meeting_value=round(26 * headline("sicc"), -5) if headline("sicc") else None,
        tmcc_ask=headline("tmcc"),
        warren_ask=headline("warren"), warren_years=warren["years_left"], warren_per_year=(warren["headline"] or {}).get("per_year"),
        changi_ask=headline("changi"), changi_years=changi["years_left"], changi_per_year=(changi["headline"] or {}).get("per_year")))

    for c in MARKET["clubs"]:
        h = c["headline"]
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
        ld = [crumbs_ld([(t("Index"), "/"), (t("Clubs"), "/clubs/"), (c["short"], f"/clubs/{c['id']}/")]), faq_ld(faqs)]
        course = {"@context": "https://schema.org", "@type": "GolfCourse", "name": c["name"]}
        if c.get("website"):
            course["sameAs"] = c["website"]
        if c.get("address"):
            course["address"] = {"@type": "PostalAddress", "streetAddress": c["address"], "addressCountry": "SG"}
        ld.append(course)
        if h:
            ld.append({"@context": "https://schema.org", "@type": "Product", "name": f"{c['name']} {h['name'].lower()} membership",
                       "category": "Golf club membership", "productID": h["uid"],
                       "offers": {"@type": "AggregateOffer", "priceCurrency": "SGD", "lowPrice": h["low"], "highPrice": h["high"],
                                  "offerCount": h["counted"], "availability": "https://schema.org/InStock"}})
        class_rosettes = {k["uid"]: rosette_svg(k["uid"], "currentColor", None, "rosette rosette-big", "full", f"Rosette for {k['uid']}") for k in c["classes"]}
        club_data = {"classes": [{**{key: k.get(key) for key in ("uid", "indicative", "low", "high", "counted", "transfer_fee", "subscription", "per_year", "last_seen")},
                                  "name": cls_name(k), "basis_line": basis_line(k), "last_sale_text": last_sale_text(k),
                                  "vs_prior": k.get("vs_prior") and {**k["vs_prior"], "text": vs_prior_text(k["vs_prior"])}} for k in c["classes"]]}
        sids = [co["source"] for co in c["courses"]] + [n["source"] for n in c["notes"]]
        for k in c["classes"]:
            sids += [k.get("transfer_fee_source"), k.get("subscription_source")] + [e["source_id"] for e in k["listings"] + k["history"] + k["quotes"]]
        sids += [e["source_id"] for e in c["unclassified"]]
        club_sources = list(dict.fromkeys(x for x in sids if x))
        when = fmt_month(AS_OF)
        desc = (t("{club} membership is {price} ({cls}) as of {date}.", club=c["name"], price=sgd(h["indicative"]), cls=cls_name(h), date=fmt_date(MARKET["as_of"])) + " "
                if h else t("{club} membership prices.", club=c["name"]) + " ")
        desc += t("Every listing, broker price, transfer fee, monthly fee and lease date, with sources.")
        paths.append(render("club.html", f"/clubs/{c['id']}/", {
            "title": t("{club} membership price {when}: {price}", club=c["short"], when=when, price=sgd(h["indicative"]) if h else t("latest listings")) + " | " + SITE["name"],
            "description": desc, "section": "clubs", "club": c, "jsonld": ld,
        }, club=c, all_listings=listings, history_series=series, history_title=htitle, faqs=faqs, class_rosettes=class_rosettes, club_data=club_data, club_sources=club_sources))

    simple = [
        ("clubs", "/clubs/", t("Golf club membership prices by club"), t("Every club we track, sorted by indicative price."),
         t("Singapore golf club membership prices by club"), t("Indicative prices, listing counts and lease dates for every Singapore golf club with transferable memberships.")),
        ("value", "/value/", t("Value a golf club membership"), t("The going price, what the transfer fee adds, and the years of golf the lease still covers."),
         t("Golf membership valuation tool for Singapore clubs"), t("Estimate what a Singapore golf club membership is worth: indicative price, transfer fee, lease left and price per lease year.")),
        ("leases", "/leases/", t("Singapore golf course lease expiry dates"), t("Which courses close, when, and what happens to the land."),
         t("Singapore golf course closures and lease dates"), t("Lease end dates for every Singapore golf course: Warren and Orchid close in 2030, Keppel Sime and SICC Bukit become public, Tanah Merah Garden ends 2035.")),
        ("method", "/method/", t("How we measure membership prices"), t("Plain rules, applied the same way every week."),
         t("How the {name} is calculated", name=SITE["name"]), t("Sources, the indicative price method, review checks and the tamper-evident record behind every figure.")),
        ("report", "/report-a-sale/", t("Report a sale price"), t("Tell us what a membership actually sold for. Names are never published."),
         t("Report a golf membership sale price"), t("Report the price a Singapore golf club membership sold for to make the index more accurate for every owner.")),
        ("brokers", "/brokers/", t("For membership brokers"), t("Get your name on the listings you bring, and enquiries sent straight to you."),
         t("For golf membership brokers"), t("Claim a verified broker profile on the Fairway Bourse. No commission on your deals.")),
        ("data", "/data/", t("Open data"), t("Everything on the site, free to reuse with credit."),
         t("Singapore golf membership price data, open licence"), t("Download weekly Singapore golf club membership prices, listings and the tamper-evident ledger under CC BY 4.0.")),
        ("contact", "/contact/", t("Contact us"), t("Questions about a price, a club, buying or selling, our data, or working together. A person reads every message."),
         t("Contact {name}", name=SITE["name"]), t("Get in touch with Fairway Bourse about Singapore golf membership prices, listings, data use, brokers or partnerships.")),
    ]
    for kind, path, h1, lede, title, desc in simple:
        ld = [crumbs_ld([(t("Index"), "/"), (h1, path)])]
        if kind == "data":
            ld.append(dataset_ld())
        if kind == "contact":
            ld.append({"@context": "https://schema.org", "@type": "ContactPage", "name": title, "url": SITE["url"] + lp(path), "inLanguage": LANGS[I.code]["html"]})
        paths.append(render("pages.html", path, {"kind": kind, "h1": h1, "lede": lede, "title": title + " | " + SITE["name"], "description": desc,
                                                  "section": kind, "jsonld": ld}))
    return paths


def main():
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
    write_data_files()
    write_seo_files(paths)
    write_chat_context()
    missing = I.missing()
    gaps = {k: len(v) for k, v in missing.items() if v}
    (ROOT / "translations" / "missing.json").write_text(json.dumps(missing, indent=1, ensure_ascii=False) + "\n")
    print(f"built {len(paths)} pages in {len(LANGS)} languages into {OUT.relative_to(ROOT)}/ (as of {MARKET['as_of']}, preview={PREVIEW})"
          + (f"; untranslated strings: {gaps} (see translations/missing.json)" if gaps else ""))


def write_data_files():
    data_dir = OUT / "data"
    data_dir.mkdir(exist_ok=True)
    public = {"as_of": MARKET["as_of"], "window_days": MARKET["window_days"], "licence": SITE["data_licence"],
              "chain_head": MARKET["chain_head"], "merkle_root": MARKET["merkle_root"], "clubs": []}
    for c in MARKET["clubs"]:
        public["clubs"].append({
            "id": c["id"], "name": c["name"], "courses": c["courses"], "years_left": c["years_left"],
            "classes": [{k2: k[k2] for k2 in ("uid", "name", "residency", "holder", "indicative", "counted", "transfer_fee", "subscription", "per_year")}
                        | {"low": k.get("low"), "high": k.get("high")} for k in c["classes"]],
        })
    (data_dir / "market.json").write_text(json.dumps(public, indent=2, ensure_ascii=False))
    events = load_events()
    (data_dir / "ledger.json").write_text(json.dumps({"as_of": MARKET["as_of"], "chain_head": MARKET["chain_head"],
                                                      "merkle_root": MARKET["merkle_root"], "events": events}, indent=1, ensure_ascii=False))
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["posted", "club_id", "class_uid", "type", "price_sgd", "source", "detail", "hash"])
    for e in events:
        if e["type"] in ("ask", "reported", "sale"):
            w.writerow([e["posted"], e["club_id"], e.get("class_uid") or "", e["type"], e["price"], e["source_id"], e.get("detail") or "", e["hash"]])
    (data_dir / "listings.csv").write_text(buf.getvalue())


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
          f"Site: {base}. Data as of {fmt_date(MARKET['as_of'])} (updated every Monday). Currency: Singapore dollars (S$).",
          f"{SITE['name']} tracks prices of transferable golf club memberships in Singapore. It is an independent price guide, not a broker, "
          "not affiliated with any club, and not an offer or a valuation for lending. Clubs approve every transfer and set their own fees.",
          f"Contact: the contact form at {base}/contact/ (a person reads every message)" + (f", or email {SITE['contact_email']}" if SITE['contact_email'] else "") + ". Use it for enquiries about buying, selling, listing, data use, corrections, press or partnerships.",
          "The site is also available in Chinese (/zh/), Japanese (/ja/) and Korean (/ko/), and prices can be shown in other currencies, converted from S$ at the week's exchange rate.", "",
          "Key pages: " + "; ".join(f"{n}: {base}{p}" for n, p in [("Home and price board", "/"), ("All clubs", "/clubs/"), ("Value a membership", "/value/"),
                                                                    ("Lease expiry dates", "/leases/"), ("How we measure", "/method/"), ("Report a sale", "/report-a-sale/"),
                                                                    ("For brokers", "/brokers/"), ("Open data", "/data/"), ("Contact us", "/contact/")]), "",
          "## Glossary", "",
          "- Indicative price: the median (middle value) of asking prices from individual listings in the last six months plus each broker's current board price (each broker counts once). Not a sold price.",
          "- Asking price: what a seller is asking in an advert.",
          "- Broker's current price: the price a membership broker publishes on its price board.",
          "- Last done / last completed sale: the most recent sale price a broker reports.",
          "- Transfer fee: the fee the club charges when a membership changes hands. Who pays it is agreed between buyer and seller.",
          "- Lease left: years until the club's land lease ends. Price per lease year = indicative price divided by years of lease left.", ""]
    L += ["## This week's price board", ""]
    for c in MARKET["clubs"]:
        h = c["headline"]
        L.append(f"- {c['name']}: " + (f"{sgd(h['indicative'])} indicative ({h['name'].lower()}; {basis_line(h)})" if h else "no price in the last six months")
                 + f". Lease: {c['years_left']} years left. Page: {base}/clubs/{c['id']}/")
    L.append("")
    for c in MARKET["clubs"]:
        L += [f"## {c['name']} ({c['short']})", "", f"Page: {base}/clubs/{c['id']}/"]
        if c.get("website"):
            L.append(f"Club website: {c['website']}")
        for co in c["courses"]:
            L.append(f"- {co['name']} course lease ends {fmt_date(co['lease_end'])}: {co['status']}.")
        L.append(f"- Years of lease left (longest course): {c['years_left']}.")
        for n in c["notes"]:
            L.append(f"- Note: {n['text']} (source: {MARKET['sources'][n['source']]['title']})")
        for k in c["classes"]:
            L += ["", f"### {c['short']} {k['name']} (id {k['uid']})"]
            if k["indicative"]:
                L.append(f"- Indicative price: {sgd(k['indicative'])}. {basis_line(k)}.")
            else:
                ls = k.get("last_seen")
                L.append("- No indicative price: nothing counted in the window." + (f" Last price seen {sgd(ls['price'])} on {fmt_date(ls['posted'])}." if ls else ""))
            if last_sale_text(k):
                L.append(f"- {last_sale_text(k)}.")
            if k.get("vs_prior"):
                v = k["vs_prior"]
                L.append(f"- Change: {v['pct']:+}% against the {'last sale' if v['type'] == 'sale' else 'report'} of {sgd(v['price'])} on {fmt_date(v['posted'])}.")
            L.append(f"- Transfer fee: {sgd(k['transfer_fee']) if k['transfer_fee'] else 'not published; ask the club'}. "
                     f"Monthly fee: {('S$' + format(k['subscription'], ',.2f')) if k['subscription'] else 'not published; ask the club'}. "
                     f"Price per lease year: {sgd(k['per_year']) if k['per_year'] else 'n/a'}.")
            for q in k["quotes"]:
                L.append(f"- Broker price: {sgd(q['price'])} from {MARKET['sources'][q['source_id']]['publisher']}, board dated {fmt_date(q['posted'])}"
                         + (" (transfer fee included)" if q.get("includes_transfer_fee") else "") + (" (too old to count)" if q["stale"] else "") + ".")
            for e in k["listings"][:12]:
                old = (AS_OF - date.fromisoformat(e["posted"])).days > MARKET["window_days"]
                L.append(f"- Listing: asking {sgd(e['price'])}, posted {fmt_date(e['posted'])} on {MARKET['sources'][e['source_id']]['publisher']}"
                         + (" (older than six months, not counted)" if old else "") + ".")
            yearly = [e for e in k["history"] if e["source_id"] == "teeup-history"]
            if yearly:
                L.append("- Yearly prices (Tee Up Marketing, local individual, transfer fee included): "
                         + ", ".join(f"{e['posted'][:4]} {sgd_short(e['price'])}" for e in yearly) + ".")
            for e in k["history"]:
                if e["source_id"] != "teeup-history":
                    L.append(f"- {'Sale' if e['type'] == 'sale' else 'Reported'}: {sgd(e['price'])} on {fmt_date(e['posted'])} ({MARKET['sources'][e['source_id']]['publisher']}).")
        unc = c["unclassified"]
        if unc:
            L.append(f"- Also {len(unc)} listing(s) that don't state the membership type, so they are not counted.")
        L += ["", f"### {c['short']} questions", ""] + [f"Q: {f['q']}\nA: {f['a']}" for f in club_faqs(c)] + [""]
    L += ["## General questions", ""] + [f"Q: {f['q']}\nA: {f['a']}" for f in home_faqs()] + [""]
    for name, path in [("How we measure", "/method/"), ("Lease expiry dates", "/leases/"), ("Report a sale", "/report-a-sale/"),
                       ("For brokers", "/brokers/"), ("Open data", "/data/"), ("Value a membership", "/value/"), ("Contact us", "/contact/")]:
        L += [f"## Page: {name} ({base}{path})", "", _page_text(path), ""]
    L += ["## Sources", ""] + [f"- {s['title']}: {s['url']}" for s in MARKET["sources"].values()]
    (OUT / "chat-context.md").write_text("\n".join(L) + "\n")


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
             f"> Weekly indicative asking prices, transfer fees and land lease dates for transferable golf club memberships in Singapore. Updated every Monday. Last update: {fmt_date(MARKET['as_of'])}.",
             "", "Indicative prices are medians of public asking prices posted in the last six months and the current prices on three brokers' published price boards (each broker counts once). Brokers' last completed sales and yearly prices back to 1990 are shown as history. Every figure on the site links to its source.", "",
             "## Indicative asking prices this week", ""]
    for c in MARKET["clubs"]:
        h = c["headline"]
        lease = "; ".join(f"{co['name']} to {co['lease_end']}" for co in c["courses"])
        price = f"{sgd(h['indicative'])} ({h['name'].lower()}; {basis_line(h)[0].lower() + basis_line(h)[1:]})" if h else "no listing in the last six months"
        if h and last_sale_text(h):
            price += f". {last_sale_text(h)}"
        lines.append(f"- [{c['name']}]({base}/clubs/{c['id']}/): {price}. Lease: {lease}.")
    lines += ["", "## Key pages", "",
              f"- [Value a membership]({base}/value/): price, transfer fee, lease left, price per lease year",
              f"- [Golf course lease expiry dates]({base}/leases/): which Singapore courses close and when",
              f"- [Method]({base}/method/): how prices are measured and checked",
              f"- [Open data]({base}/data/): market.json, listings.csv and the hash-chained ledger, CC BY 4.0", "",
              "## Data", "",
              f"- {base}/data/market.json", f"- {base}/data/listings.csv", f"- {base}/data/ledger.json", "", "## Languages", "",
              f"Every page is also available in Chinese ({base}/zh/), Japanese ({base}/ja/) and Korean ({base}/ko/). Prices are recorded in Singapore dollars."]
    (OUT / "llms.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
