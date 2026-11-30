# Fairway Bourse: design plan

Working name. Change it in `site.json` and every page follows.

## Brief

- **Subject:** transferable golf club memberships in Singapore, an asset that trades like a small property.
- **Audience:** owners and buyers (mostly 40 to 65, wealthy, not crypto people), brokers, company finance teams holding corporate memberships.
- **Primary job:** answer "what is this membership worth right now?" in one glance, then earn trust so trading happens here later.

## The idea

A membership is a title, and titles used to be engraved certificates. The site behaves like a register of certificates:

- Each club is a **denomination**, with its own engraving ink, the way banknotes and bond certificates use a different ink per value.
- Each membership class gets a **guilloché rosette**, the fine engraved line pattern from banknotes. It is generated from the class's permanent ID, so it works as a fingerprint. When memberships are tokenized, the same rosette becomes the face of the token.
- Everything else is quiet and exact, like a good newspaper graphics desk: tabular figures, right-aligned prices, a date and source on every number.

## Colour

| Name | Hex | Use |
|---|---|---|
| Paper | `#FBFBF8` | page ground (neutral white, not cream) |
| Ink | `#17211E` | text |
| Bond green | `#12463D` | dominant field: masthead band, footer, flagship ink |
| Rule | `#D9DCD5` | hairlines, table rules |
| Graphite | `#5B6661` | secondary text |
| Seal red | `#B7341F` | used rarely: lease cliffs, warnings, "no renewal" |

Club inks (one per club, used for its rosette and page header): SICC bond green, Sentosa marine `#22406F`, Tanah Merah sepia `#6A3B22`, Laguna slate `#2D5A66`, Seletar plum `#4E3563`, Changi ochre `#7A5B13`, Warren umber `#5C4938`, Orchid claret `#7A2E4D`, Keppel olive `#3D4D2B`.

Dark theme is the same register at night: a deep green-black ground with paper-coloured ink.

## Type

Fonts are self-hosted (faster, no third-party requests) and open-licence.

- **Bodoni Moda** (high-contrast Didone, the lettering family of banknotes, share certificates and luxury watch dials): club names, page titles and every big price. Prices set the currency mark small ("S$") against the engraved figures, the way price tags and statements do.
- **Schibsted Grotesk** (made for a Scandinavian news publisher): all interface text, tables and body copy. Proportional figures, because its tabular figures read like a typewriter.

Avoided because they read as AI-made: Inter, Geist, Space Grotesk, DM Sans, Manrope, Satoshi, General Sans, Playfair, Instrument Serif, Fraunces, Bricolage Grotesque, monospace data labels.

## Reference sites and what was taken from each

- **StockX:** the club page is a market page: the title as the "product shot", membership types as size-style chips, the price huge, market stats, then every listing.
- **Chrono24:** calm price-history chart with a soft area fill, no trading-app noise.
- **Masterworks:** a "where these numbers come from" panel on every club page with dated sources and the record's fingerprint.
- **Hodinkee:** editorial restraint: one lead story with a big figure, two shorter notes.
- **Mercury:** crisp white panels, soft shadows, pill toggles and chips for the software parts.
- **Golf heritage:** deep green fields and an honours-board register on the home page.

## Layout

```
nav ─────────────────────────────────────────────────────────
BOND GREEN BAND (guilloché texture, full bleed)
  Title (paper)                         Week of 23 Nov 2026
  ┌ certificate: the market board ───────────────────────────┐
  │ (rosette) Club / class      ask       range    lease  n   │
  │ ...one row per club, sorted by price...                   │
  └──────────────────────────────────────────────────────────┘
PAPER
  Value my membership   [club] [class]  →  big result, net figures
  Lease runway chart    2026 ───────2030 cliff──── 2035 ── 2040
  Market notes          three sourced facts
  Report a sale | For brokers
  Questions
GREEN FOOTER
```

Club page: certificate header in the club's ink, indicative ask with range, fees, lease per course, price per remaining lease year, every listing with source and date, questions.

## Rules

- No uppercase eyebrows, no numbered markers, no coloured word in headlines, no identical card grids, no `→` on buttons.
- Every figure shows where it came from and when.
- One motion only: the rosette draws itself once on load (off under reduced motion).
- Sentence case everywhere. Buttons say what happens: "Value my membership", "Send sale price".
