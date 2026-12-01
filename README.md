# Fairway Bourse

Weekly indicative prices for Singapore's transferable golf club memberships, with transfer fees, lease dates and a tamper-evident record of every figure.

## What's in here

| Path | What it does |
|---|---|
| `data/registry.json` | The register: clubs, courses, lease dates, membership classes with permanent IDs, fees, and every source |
| `data/events.jsonl` | The record: every price, sale and transfer count, hash-chained |
| `data/sources.json` | Switch each data source on or off |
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
- **Malaysia** (RM): Carousell Malaysia listings each week; Mudah.my adverts only by hand (its robots.txt bans automated access); broker feeds by agreement.
- **Philippines** (₱): clubs are owned through SEC-registered shares. Prices come from club share brokers and Leechiu quoted in the press, the quarterly high and low bids in each club's SEC annual report, and Carousell Philippines.
- **Thailand, Indonesia, Vietnam**: clubs mostly sell memberships themselves and resale prices are rarely published. The main clubs are "watched" and get a page as soon as anything is recorded.

A club outside Singapore gets its own page once a price is recorded. Where a club has no live listing, the site shows its **last reported price** from the last 18 months, labelled with who reported it and when, never called indicative.

To add a club: add it to `pipeline/add_sea_register.py` (name, city, classes, a name pattern) and run it. `pipeline/backfill_sea.py` holds the prices found when the countries were added.

## Data sources

Weekly (every Monday):
- Carousell Singapore, Malaysia and the Philippines: individual asking prices (`pipeline/sources/carousell.py`; switch each on or off in `data/sources.json`). Check Carousell's terms before relying on it long term.
- Broker price boards (`pipeline/sources/brokers.py`): Singolf Services, Tee Up Marketing and Active Golf Services. Each broker's current price counts once; a board not updated for 60 days stops counting.
- Partner feeds (`pipeline/sources/partner_feeds.py`): a CSV or published Google Sheet that a broker or marketplace keeps up to date, read only with their written agreement. Add them to `data/partner_feeds.json`. This is the route for sites we may not scrape.
- SICC committee transfer counts, club fee pages, exchange rates.

Monthly (first Monday):
- News check (`pipeline/sources/news_watch.py`): searches known news sites in all six countries for reported prices. Unknown sites are skipped; figures far from the current price are held for review.
- Philippine SEC filings (`pipeline/sources/ph_filings.py`): reads the quarterly high and low bid table from each club's annual report.

Loaded once: Tee Up's yearly price history 1990 to 2025 (`pipeline/backfill_teeup_history.py`).

Never scraped: ClubMarket SG (terms forbid it), Mudah.my (robots.txt forbids automated access), Facebook groups. Ask them for a partner feed instead.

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

## The path to tokenized titles

Built from day 1:
- Every membership class has a permanent ID (`FB-SG-SICC-ORD-L`) that never changes.
- Every figure is an append-only, hash-chained event. Changing history breaks the chain (`pipeline/ledger.py`).
- Each build publishes the chain head and a Merkle root (a single fingerprint of the whole record) in `/data/ledger.json`.
- Each class has a guilloché rosette generated from its ID, ready to be the token's face.
- `supabase/schema.sql` has a `memberships` table with token columns, waiting.

Next steps when trading starts:
1. **Anchor the weekly Merkle root on Base.** One cheap transaction a week proves the record existed unaltered on that date.
2. **Mint one token per membership traded through you**, holding the class ID and a hash of the membership number. Keep users' wallets invisible.
3. **Only whole memberships.** Never sell fractions: fractions turn a membership into an investment product that needs a licence.

## Honest limits

- Prices are **asking** prices. Sold prices reported through the site will lead the index as they arrive.
- Some listings don't state the membership type. Those are shown on the club page as "Type not stated" and are not counted.
- Carousell is currently the main listing source. Read Carousell's terms before relying on it long term. If needed, switch it off in `data/sources.json` and rely on direct submissions.
- `site.json` uses placeholder values for the domain and contact email. Replace them before launch.
