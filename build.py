"""Builds the static site.

    python build.py                 # production build into dist/ (clean URLs)
    python build.py --preview       # self-contained preview into preview/ (relative links)
    BUILD_DATE=2026-11-30 python build.py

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
from jinja2 import Environment, FileSystemLoader, select_autoescape  # noqa: E402
from guilloche import rosette_svg, wave_band_data_uri  # noqa: E402
from ledger import load as load_events  # noqa: E402
from market import build_market  # noqa: E402

PREVIEW = "--preview" in sys.argv
OUT = ROOT / ("preview" if PREVIEW else "dist")
SITE = json.loads((ROOT / "site.json").read_text())
AS_OF = date.fromisoformat(os.environ.get("BUILD_DATE", date.today().isoformat()))
MARKET = build_market(AS_OF)
CLUBS = {c["id"]: c for c in MARKET["clubs"]}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def fmt_date(s):
    d = date.fromisoformat(s) if isinstance(s, str) else s
    return f"{d.day} {MONTHS[d.month - 1]} {d.year}"


def fmt_month(s):
    d = date.fromisoformat(s) if isinstance(s, str) else s
    return f"{MONTHS[d.month - 1]} {d.year}"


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


def make_url(current_path: str):
    """Link helper. Production: absolute clean URLs. Preview: relative file links."""
    def u(target: str) -> str:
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


env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                  trim_blocks=True, lstrip_blocks=True)
env.globals.update(sgd_short=sgd_short, fmt_date=fmt_date, fmt_month=fmt_month, fmt_year=fmt_year, year_frac=year_frac,
                   site=SITE, market=MARKET)

# ---------- shared visuals ----------
ROSETTES_SMALL = {c["id"]: rosette_svg((c["headline"] or c["classes"][0])["uid"], "currentColor", 40, "rosette rosette-sm", "lite")
                  for c in MARKET["clubs"]}
SEAL = rosette_svg("FAIRWAY-BOURSE-SEAL", "currentColor", None, "rosette rosette-seal", "full", "Fairway Bourse seal")
MARK = rosette_svg("FAIRWAY-BOURSE-SEAL", "currentColor", 26, "rosette rosette-mark", "lite")

for _c in MARKET["clubs"]:
    for _k in _c["classes"]:
        ls = _k.get("last_sale")
        _k["last_sale_text"] = (f"Last done {sgd(ls['price'])}: {MARKET['sources'][ls['source_id']]['publisher']}, {fmt_date(ls['posted'])}"
                                if ls else None)

# ---------- data for the valuation tool ----------
TOOL_DATA = {"as_of": MARKET["as_of"], "clubs": []}
for c in MARKET["clubs"]:
    TOOL_DATA["clubs"].append({
        "id": c["id"], "name": c["name"], "short": c["short"], "years_left": c["years_left"],
        "url_path": f"/clubs/{c['id']}/",
        "classes": [{"uid": k["uid"], "name": k["name"], "indicative": k["indicative"], "low": k.get("low"),
                     "high": k.get("high"), "counted": k["counted"], "transfer_fee": k["transfer_fee"], "basis_line": k["basis_line"],
                     "per_year": k["per_year"], "last_seen": k.get("last_seen")} for k in c["classes"]],
    })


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
        cost = (f"As of {fmt_date(MARKET['as_of'])}, indicative prices run from {sgd(lo['headline']['indicative'])} at {lo['name']} "
                f"to {sgd(hi['headline']['indicative'])} at {hi['name']}. ")
    else:
        cost = "This week's listings are still being collected. "
    return [
        {"q": "How much does a golf club membership cost in Singapore?",
         "a": cost + f"Clubs also charge a transfer fee, from {sgd(min(fees))} to {sgd(max(fees))} "
              f"for the memberships we track, plus a monthly subscription."},
        {"q": "Which Singapore golf courses are closing?",
         "a": "Warren Golf & Country Club (lease ends 31 Oct 2030) and Orchid Country Club (31 Dec 2030) will not have their leases renewed and the land is zoned for housing. "
              "Keppel Club's Sime course and SICC's Bukit course end on 31 Dec 2030 and become a public course. Tanah Merah's Garden course ends on 31 Dec 2035. "
              "The public Mandai Executive Golf Course closes on 31 Dec 2026. Source: Ministry of Law, 7 July 2025."},
        {"q": "Is the indicative price what I would get if I sold?",
         "a": "Not exactly. It is the median of asking prices from listings in the last six months and the current prices on brokers' published price boards. Sellers often accept less, and transfer fees and agent fees change what each side ends up paying or receiving. Brokers' last completed sales are shown next to it on each club page."},
        {"q": "Who pays the transfer fee when a membership is sold?",
         "a": "Buyer and seller agree it between them. Orchid Country Club's rules, for example, ask both sides to state whether the agreed price includes the transfer fee. Always confirm which way a quoted price works."},
        {"q": "How often are prices updated?",
         "a": "Every Monday. Each club page shows the date of every listing and broker price counted."},
        {"q": "Where does the data come from?",
         "a": "Public listings on Carousell, the price boards of three membership brokers (Singolf Services, Tee Up Marketing and Active Golf Services), Tee Up's yearly price history back to 1990, the clubs' own published fees and transfer records, and government lease announcements. Every figure links to its source."},
    ]


def club_faqs(c):
    h = c["headline"]
    out = []
    yr = AS_OF.year
    if h:
        out.append({"q": f"How much is a {c['short']} membership in {yr}?",
                    "a": f"The indicative price for a {c['short']} {h['name'].lower()} membership is {sgd(h['indicative'])} as of {fmt_date(MARKET['as_of'])}. "
                         + h["basis_line"] + "."
                         + (f" {h['last_sale_text']}." if h.get("last_sale_text") else "")})
    else:
        ls = c["classes"][0].get("last_seen")
        out.append({"q": f"How much is a {c['short']} membership in {yr}?",
                    "a": f"No {c['short']} membership has been listed in the last six months." + (f" The last listing we saw asked {sgd(ls['price'])} in {fmt_month(ls['posted'])}." if ls else "")})
    fee_bits = [f"{k['name']}: {sgd(k['transfer_fee'])}" for k in c["classes"] if k["transfer_fee"]]
    if fee_bits:
        out.append({"q": f"What is the {c['short']} membership transfer fee?", "a": "; ".join(fee_bits) + ". Fees change, so confirm with the club before you agree a price."})
    courses = "; ".join(f"{co['name']} course to {fmt_date(co['lease_end'])} ({co['status']})" for co in c["courses"])
    out.append({"q": f"When does {c['name']}'s lease end?", "a": courses + ". Source: Ministry of Law."})
    if h and h["per_year"]:
        out.append({"q": f"How much does a year of golf at {c['short']} cost?",
                    "a": f"At the indicative price of {sgd(h['indicative'])} and {c['years_left']} years of lease left, about {sgd(h['per_year'])} per year before monthly fees and the transfer fee."})
    return out


def faq_ld(faqs):
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": f["q"], "acceptedAnswer": {"@type": "Answer", "text": f["a"]}} for f in faqs]}


def crumbs_ld(items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE["url"] + p} for i, (n, p) in enumerate(items)]}


ORG_LD = {"@context": "https://schema.org", "@type": "Organization", "name": SITE["name"], "url": SITE["url"],
          "logo": SITE["url"] + "/favicon.svg", "areaServed": "SG"}
if SITE.get("contact_email"):
    ORG_LD["email"] = SITE["contact_email"]
SITE_LD = {"@context": "https://schema.org", "@type": "WebSite", "name": SITE["name"], "url": SITE["url"], "inLanguage": "en-SG"}
DATASET_LD = {
    "@context": "https://schema.org", "@type": "Dataset",
    "name": "Singapore golf club membership price index",
    "description": "Weekly indicative asking prices, transfer fees and land lease dates for transferable golf club memberships in Singapore, with the source and date of every figure.",
    "url": SITE["url"] + "/data/", "creator": {"@type": "Organization", "name": SITE["name"], "url": SITE["url"]},
    "license": SITE["data_licence_url"], "isAccessibleForFree": True, "spatialCoverage": "Singapore",
    "temporalCoverage": f"2022-12-01/{MARKET['as_of']}", "dateModified": MARKET["as_of"], "inLanguage": "en",
    "keywords": ["golf club membership", "Singapore", "membership price", "SICC", "Sentosa Golf Club", "Tanah Merah Country Club", "transfer fee", "golf course lease"],
    "variableMeasured": ["Indicative asking price (SGD)", "Transfer fee (SGD)", "Monthly subscription (SGD)", "Land lease end date"],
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
    title = f"{h['name']}, {first} to this week"
    return {"points": pts, "ink": c["ink"]}, title


def render(template, path, page, **ctx):
    u = make_url(path)
    html = env.get_template(template).render(page=page, u=u, rosette_mark=MARK, seal=SEAL, rosettes_small=ROSETTES_SMALL,
                                             public_config={"supabase_url": SITE["supabase_url"], "supabase_anon_key": SITE["supabase_anon_key"],
                                                            "preview": PREVIEW, "base": (u("/")[:-len("index.html")] if PREVIEW else "/")},
                                             tool_data=TOOL_DATA, **ctx)
    file = OUT / (path.lstrip("/") + ("index.html" if path.endswith("/") else ""))
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(html)
    return path


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static", ignore=shutil.ignore_patterns("archivo*", "brygada*"))
    css = (OUT / "static/css/site.css").read_text().replace("__WAVE_URI__", wave_band_data_uri("#A9CDBF", 0.22))
    (OUT / "static/css/site.css").write_text(css)

    paths = []
    priced = [c for c in MARKET["clubs"] if c["headline"]]
    week_of = AS_OF - timedelta(days=AS_OF.weekday())
    warren, changi = CLUBS["warren"], CLUBS["changi"]
    home_q = home_faqs()
    paths.append(render("home.html", "/", {
        "title": f"Singapore golf membership prices this week | {SITE['name']}",
        "description": f"What SICC, Sentosa, Tanah Merah, Laguna, Seletar, Warren, Orchid, Changi and Keppel memberships are asking this week, with transfer fees and lease expiry dates. Updated every Monday.",
        "path": "/", "section": "home",
        "jsonld": [ORG_LD, SITE_LD, DATASET_LD, faq_ld(home_q)],
    }, faqs=home_q, priced_clubs=len(priced), week_of=week_of.isoformat(),
        sicc_ask=headline("sicc"), sicc_meeting_value=round(26 * headline("sicc"), -5) if headline("sicc") else None,
        tmcc_ask=headline("tmcc"),
        warren_ask=headline("warren"), warren_years=warren["years_left"], warren_per_year=(warren["headline"] or {}).get("per_year"),
        changi_ask=headline("changi"), changi_years=changi["years_left"], changi_per_year=(changi["headline"] or {}).get("per_year")))

    for c in MARKET["clubs"]:
        h = c["headline"]
        listings = []
        names = {k["uid"]: k["name"] for k in c["classes"]}
        for k in c["classes"]:
            for e in k["listings"]:
                listings.append({**e, "class_name": names[k["uid"]]})
        for e in c["unclassified"]:
            listings.append({**e, "class_name": "Type not stated"})
        for e in listings:
            e["stale"] = (AS_OF - date.fromisoformat(e["posted"])).days > MARKET["window_days"]
        listings.sort(key=lambda e: e["posted"], reverse=True)
        series, htitle = history_for(c)
        faqs = club_faqs(c)
        ld = [crumbs_ld([("Index", "/"), ("Clubs", "/clubs/"), (c["short"], f"/clubs/{c['id']}/")]), faq_ld(faqs)]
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
        club_data = {"classes": [{key: k.get(key) for key in ("uid", "name", "indicative", "low", "high", "counted", "transfer_fee", "subscription", "per_year", "last_seen", "vs_prior", "basis_line", "last_sale_text")} for k in c["classes"]]}
        sids = [co["source"] for co in c["courses"]] + [n["source"] for n in c["notes"]]
        for k in c["classes"]:
            sids += [k.get("transfer_fee_source"), k.get("subscription_source")] + [e["source_id"] for e in k["listings"] + k["history"]]
        sids += [e["source_id"] for e in c["unclassified"]]
        club_sources = list(dict.fromkeys(x for x in sids if x))
        when = f"{MONTHS[AS_OF.month - 1]} {AS_OF.year}"
        desc = (f"{c['name']} membership is asking {sgd(h['indicative'])} ({h['name'].lower()}) as of {fmt_date(MARKET['as_of'])}. "
                if h else f"{c['name']} membership prices, ")
        desc += "Every listing, transfer fees, monthly fees and lease expiry, with sources."
        paths.append(render("club.html", f"/clubs/{c['id']}/", {
            "title": f"{c['short']} membership price {when}: {sgd(h['indicative']) if h else 'latest listings'} | {SITE['name']}",
            "description": desc, "path": f"/clubs/{c['id']}/", "section": "clubs", "club": c, "jsonld": ld,
        }, club=c, all_listings=listings, history_series=series, history_title=htitle, faqs=faqs, class_rosettes=class_rosettes, club_data=club_data, club_sources=club_sources))

    simple = [
        ("clubs", "/clubs/", "Golf club membership prices by club", "Every club we track, sorted by indicative asking price.",
         f"Singapore golf club membership prices by club | {SITE['name']}", "Indicative asking prices, listing counts and lease dates for every Singapore golf club with transferable memberships."),
        ("value", "/value/", "Value a golf club membership", "The going asking price, what the transfer fee adds, and the years of golf the lease still covers.",
         f"Golf membership valuation tool for Singapore clubs | {SITE['name']}", "Estimate what a Singapore golf club membership is worth: indicative price, transfer fee, lease left and price per lease year."),
        ("leases", "/leases/", "Singapore golf course lease expiry dates", "Which courses close, when, and what happens to the land.",
         f"Singapore golf course closures and lease dates | {SITE['name']}", "Lease end dates for every Singapore golf course: Warren and Orchid close in 2030, Keppel Sime and SICC Bukit become public, Tanah Merah Garden ends 2035."),
        ("method", "/method/", "How we measure membership prices", "Plain rules, applied the same way every week.",
         f"How the {SITE['name']} is calculated", "Sources, the indicative price method, review checks and the tamper-evident record behind every figure."),
        ("report", "/report-a-sale/", "Report a sale price", "Tell us what a membership actually sold for. Names are never published.",
         f"Report a golf membership sale price | {SITE['name']}", "Report the price a Singapore golf club membership sold for to make the index more accurate for every owner."),
        ("brokers", "/brokers/", "For membership brokers", "Get your name on the listings you bring, and enquiries sent straight to you.",
         f"For golf membership brokers | {SITE['name']}", "Claim a verified broker profile on the Fairway Bourse. No commission on your deals."),
        ("data", "/data/", "Open data", "Everything on the site, free to reuse with credit.",
         f"Singapore golf membership price data, open licence | {SITE['name']}", "Download weekly Singapore golf club membership prices, listings and the tamper-evident ledger under CC BY 4.0."),
    ]
    for kind, path, h1, lede, title, desc in simple:
        ld = [crumbs_ld([("Index", "/"), (h1, path)])]
        if kind == "data":
            ld.append(DATASET_LD)
        paths.append(render("pages.html", path, {"kind": kind, "h1": h1, "lede": lede, "title": title, "description": desc,
                                                  "path": path, "section": kind, "jsonld": ld}))

    write_data_files()
    write_seo_files(paths)
    write_chat_context()
    print(f"built {len(paths)} pages into {OUT.relative_to(ROOT)}/ (as of {MARKET['as_of']}, preview={PREVIEW})")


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
          f"Contact: {SITE['contact_email'] or 'no public email yet; use the forms on the site'}.", "",
          "Key pages: " + "; ".join(f"{n}: {base}{p}" for n, p in [("Home and price board", "/"), ("All clubs", "/clubs/"), ("Value a membership", "/value/"),
                                                                    ("Lease expiry dates", "/leases/"), ("How we measure", "/method/"), ("Report a sale", "/report-a-sale/"),
                                                                    ("For brokers", "/brokers/"), ("Open data", "/data/")]), "",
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
        L.append(f"- {c['name']}: " + (f"{sgd(h['indicative'])} indicative ({h['name'].lower()}; {h['basis_line']})" if h else "no price in the last six months")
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
                L.append(f"- Indicative price: {sgd(k['indicative'])}. {k['basis_line']}.")
            else:
                ls = k.get("last_seen")
                L.append("- No indicative price: nothing counted in the window." + (f" Last price seen {sgd(ls['price'])} on {fmt_date(ls['posted'])}." if ls else ""))
            if k.get("last_sale_text"):
                L.append(f"- {k['last_sale_text']}.")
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
                       ("For brokers", "/brokers/"), ("Open data", "/data/"), ("Value a membership", "/value/")]:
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
        price = f"{sgd(h['indicative'])} ({h['name'].lower()}; {h['basis_line'][0].lower() + h['basis_line'][1:]})" if h else "no listing in the last six months"
        if h and h.get("last_sale_text"):
            price += f". {h['last_sale_text']}"
        lines.append(f"- [{c['name']}]({base}/clubs/{c['id']}/): {price}. Lease: {lease}.")
    lines += ["", "## Key pages", "",
              f"- [Value a membership]({base}/value/): price, transfer fee, lease left, price per lease year",
              f"- [Golf course lease expiry dates]({base}/leases/): which Singapore courses close and when",
              f"- [Method]({base}/method/): how prices are measured and checked",
              f"- [Open data]({base}/data/): market.json, listings.csv and the hash-chained ledger, CC BY 4.0", "",
              "## Data", "",
              f"- {base}/data/market.json", f"- {base}/data/listings.csv", f"- {base}/data/ledger.json"]
    (OUT / "llms.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
