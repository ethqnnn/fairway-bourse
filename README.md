# Fairway Bourse

Weekly golf club membership prices for Southeast Asia, with transfer fees, lease dates and the source of every figure.

## What's in here

| Path | What it does |
|---|---|
| `data/registry.json` | The register: clubs, courses, lease dates, membership classes with permanent IDs, fees, and every source |
| `data/events.jsonl` | The record: every price, sale and transfer count, append-only |
| `data/sources.json` | Switch each data source on or off |
| `data/source_register.json` | Every website read (or refused), its terms and robots.txt findings, and the decision |
| `pipeline/` | Weekly collection, review rules, the ledger, valuation maths, rosette generator |
| `build.py` | Builds the site into `dist/` (`--preview` builds a self-contained copy) |
| `templates/`, `static/` | Pages, styles, script, self-hosted fonts |
| `supabase/schema.sql` | Database for owner sign-ups, sale reports and broker claims |
| `.github/workflows/weekly.yml` | Runs every Monday 09:17 SGT |
| `DESIGN.md` | The design system and why it looks the way it does |

## Go live (about an hour)

1. **Domain.** Buy one (e.g. `fairwaybourse.com` from a `.sg` registrar). Put it in `site.json` under `url`.
2. **GitHub.** Create a private repo and push this folder.
3. **Vercel.** Import the repo. It reads `vercel.json` and builds automatically. Add your domain.
4. **Firecrawl.** In GitHub: Settings, Secrets, Actions, add `FIRECRAWL_API_KEY`. The weekly run uses roughly 100 to 150 credits.
5. **Supabase.** Create a project, run `supabase/schema.sql` in the SQL editor, then copy the project URL and the anon (public) key into `site.json`. The forms start saving straight away. The public key can only insert rows, never read them.
6. **Run it once.** GitHub, Actions, Weekly prices, Run workflow.

## Get found (Google, Bing and AI assistants)

Already built in:
- One page per club, titled the way people search ("SICC membership price Nov 2026: S$358,000").
- Every figure is plain HTML, readable without JavaScript.
- Structured data: Organization, WebSite, Dataset, FAQPage, BreadcrumbList, GolfCourse and Product with AggregateOffer.
- `sitemap.xml`, `robots.txt` that welcomes AI crawlers (GPTBot, ClaudeBot, PerplexityBot, Google-Extended and others), and `llms.txt` with this week's prices in plain text for AI assistants.
- Open data under CC BY 4.0 (`/data/`). Free reuse with credit is how you earn citations and links.
- IndexNow pings after every weekly update, so Bing (which also feeds ChatGPT search and Copilot) picks up new prices within hours.

You do once, after the domain is live:
1. **Google Search Console:** add the domain, verify by DNS, submit `/sitemap.xml`.
2. **Bing Webmaster Tools:** import from Search Console in one click, submit the sitemap.
3. **Press:** the lease-closure page and the SICC transfer numbers are newsworthy. Send them to CNA, The Straits Times, The Edge Singapore and The Peak. One citation from a news site does more than any amount of on-page work.
4. **Golf communities:** post the weekly board in Singapore golf Facebook groups and on Reddit (r/singapore, r/golf), linking to the club pages.

## Countries

Six countries are in the register (`data/registry.json`, "countries"), each priced in its own currency:

- **Singapore** (S$): listings, three broker boards, history back to 1990, land leases.
- **Malaysia** (RM): Carousell Malaysia and Mudah.my adverts only by hand (Carousell's terms and Mudah's robots.txt ban automated access); broker feeds by agreement.
- **Philippines** (₱): clubs are owned through SEC-registered shares. Prices come from club share brokers and Leechiu quoted in the press, the quarterly high and low bids in each club's SEC annual report, and adverts recorded by hand.
- **Thailand, Indonesia, Vietnam**: clubs mostly sell memberships themselves and resale prices are rarely published. The main clubs are "watched" and get a page as soon as anything is recorded.

A club outside Singapore gets its own page once a price is recorded. Where a club has no live listing, the site shows its **last reported price** from the last 18 months, labelled with who reported it and when, never called indicative.

To add a club: add it to `pipeline/add_sea_register.py` (name, city, classes, a name pattern) and run it. `pipeline/backfill_sea.py` holds the prices found when the countries were added.

## Data sources

Weekly (every Monday):
- Carousell Singapore, Malaysia and the Philippines: switched off on 2 Dec 2026 because Carousell's Terms of Service (section 2) ban scrapers, bots and other automated access. The code stays in `pipeline/sources/carousell.py` but must not be re-enabled without Carousell's written permission. Carousell adverts go in the hand-check sheet instead.
- Broker price boards (`pipeline/sources/brokers.py`): Singolf Services, Tee Up Marketing and Active Golf Services (including its Malaysia tab, so Palm Resort in Johor, converted from S$ to ringgit). Each broker's current price counts once; a board not updated for 60 days stops counting.
- Partner feeds (`pipeline/sources/partner_feeds.py`): a CSV or published Google Sheet that a broker or marketplace keeps up to date, read only with their written agreement. Add them to `data/partner_feeds.json`. This is the route for sites we may not scrape.
- SICC committee transfer counts, club fee pages, exchange rates.

Monthly (first Monday):
- News check (`pipeline/sources/news_watch.py`): every Monday, searches known news sites in all six countries for reported prices. Only sites marked `automatic` in the source register are read (22 of 33 on 21 Dec 2026; the other 11 forbid bots, AI processing or charge programs to read).
- countryclub.ph board (`pipeline/sources/countryclub_ph.py`): Philippine club share buying and selling prices, weekly. A selling price counts as the board's current price; a buying price alone goes in the history.
- Philippine SEC filings (`pipeline/sources/ph_filings.py`): reads the quarterly high and low bid table from each club's annual report.

Loaded once: Tee Up's yearly price history 1990 to 2025 (`pipeline/backfill_teeup_history.py`).

Never scraped: ClubMarket SG (terms forbid it), Mudah.my (robots.txt forbids automated access), Keppel Club and the Philippine SEC site (bot checks), Facebook groups. JT Memberships agreed but publishes no prices (pricing on request); ask them for a price sheet as a partner feed.

### The source check (`data/source_register.json`, `pipeline/sources/gate.py`)

Every page the jobs read goes through `gate.check` first, inside `sources/firecrawl.py`, so no source can skip it:

1. The site must be in `data/source_register.json` with a decision that allows the use (`automatic` for prices, `watch_only` for fee-page fingerprints, `public_filing` for SEC filing PDFs). `hand_only`, `permission_needed`, `excluded`, `review` and unknown sites are never read.
2. The site's robots.txt is fetched fresh on every run and must allow the page for both `FairwayBourse` and `FirecrawlAgent`. A Content-Signal of `ai-input=no` blocks price reading, because prices are pulled out by a language model.
3. If robots.txt cannot be read (time-out, server error, a bot-check page), the site is skipped for that run. It fails closed.

Every skip is listed in `data/weekly_report.md` under "Skipped by the source check". To add a source: read its terms and robots.txt, add it to the register with what you found and the date, then add it to the code.

Held items go to `data/review.jsonl`. Delete any line you reject, then run `python pipeline/approve.py`.

## Languages and currencies

English pages are at the root; Chinese, Japanese and Korean at /zh/, /ja/ and /ko/, each with hreflang links so search engines show the right one. Text lives in `translations/<code>.json`, keyed by the English wording. After any wording change, `python build.py` lists untranslated text in `translations/missing.json`. To add a language (for example Bahasa Melayu or Thai), add it to `LANGS` in `i18n.py` and create its JSON file.

Every price is recorded in its club's own currency. English opens in "Local" (each club in its own currency); Chinese, Japanese and Korean open in CNY, JPY and KRW. Visitors can pick any of 14 currencies; rates come from ExchangeRate-API each week (`pipeline/fx.py`). A listing advertised in another currency (a Johor club priced in S$) is converted when recorded and keeps its original price.

## Contact page

`/contact/` saves messages to the `contact_messages` table in Supabase. Run `supabase/002_contact_messages.sql` once in the Supabase SQL Editor, then read messages in the Table Editor.

## Site assistant (chatbot)

`api/chat/index.js` is a Vercel function. It answers only from `chat-context.md`, which `build.py` writes every build from the same data as the pages, so it is always as current as the site. It uses Claude Haiku 5.5.

To switch it on: create an API key at console.anthropic.com, set a monthly spend limit there, then in Vercel go to the project, Settings, Environment Variables, add `ANTHROPIC_API_KEY` for Production, and redeploy. Until then the chat window says it isn't switched on yet.

## Weekly routine

The workflow commits `data/weekly_report.md`: what moved, what was held for review, and any club fee page that changed.

- **Held for review:** open `data/review.jsonl`, delete anything wrong, then run `python pipeline/approve.py`.
- **Fee page changed:** read the club's page and update `data/registry.json`.

## Security

- **Keys.** The only key in the site is the Supabase publishable key, which is meant to be public. The Anthropic, Resend and Firecrawl keys live only in Vercel and GitHub Secrets, never in the repo.
- **Database.** Run `supabase/003_hardening.sql` once. The public key can then only add rows to the four form tables: no reading, editing or deleting. Every field has a size cap, visitors can't mark their own reports as verified, and a flood brake stops each form at 40 rows in 10 minutes, 500 a day and 5 per email a day.
- **Functions.** `/api/chat/` and `/api/notify/` only answer POSTs from this site's own pages (Origin and Sec-Fetch-Site checks), with per-visitor and overall limits. Confirmation emails only contain fixed wording from our own lookup, never text a visitor typed, and go to an address at most once a day, so the forms can't be used to spam people from our domain.
- **Headers.** `vercel.json` sets a strict Content-Security-Policy, HSTS, no framing and a locked-down Permissions-Policy. The build fails if an inline script changes without its hash being added to the CSP.
- **Outside the code** (set in dashboards): Vercel Firewall rate-limit rule on `/api/`, an Anthropic monthly spend limit, Supabase sign-ups switched off, a DMARC record, and two-factor sign-in on every account.

## Honest limits

- Prices are **asking** prices. Sold prices reported through the site will lead the index as they arrive.
- Some listings don't state the membership type. Those are shown on the club page as "Type not stated" and are not counted.
- Carousell is no longer collected automatically (its terms forbid it). Listing prices now come from the hand-check form, broker price boards, partner feeds and direct submissions.
- Hand-check form: a Google Form (club, membership, price, kind, posted, currency, link) whose responses sheet is published as CSV; paste that link into the hand-check entry in data/partner_feeds.json. .github/workflows/daily.yml reads it every morning at 07:23 Singapore time, so a price entered one day is live the next morning. Each row is credited to the site the advert was on (Carousell, Mudah, Facebook or other), recorded by hand.
- `site.json` uses placeholder values for the domain and contact email. Replace them before launch.
