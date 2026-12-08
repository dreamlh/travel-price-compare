---
name: travel-price-compare
description: Compare prices for flights, trains, buses, ferries, hotels, Airbnb and other stays across many sites, using whatever travel connectors are available plus a browser, and return an all-in, like-for-like ranking with links. Search and compare only, never books or pays. Use for any "find me the cheapest/best way to get to X", "compare hotels/Airbnb in Y", or trip-cost question.
---

# Travel price comparison (search-only)

Goal: for each leg and each stay, find the options a careful human would find after an hour
on Google Flights, Skyscanner, Google Hotels, Booking.com, Airbnb and rail/ferry operators,
then compare them on **true all-in cost for the whole party**, with travel time and risk
shown next to price.

## Hard limits

- **Search and compare only.** Stop at results pages. Never click Book/Reserve/Continue to
  payment, never sign in, never type names, passport, card or contact details.
- Hand the user links; they book themselves.
- Cookie banners: pick the most privacy-preserving option ("Reject all" / "Necessary only").
- CAPTCHA or bot check: do not try to solve or retry it. Abort immediately, note "blocked",
  give the user the link, move on.
- Prices are snapshots. Always say when each price was checked.

## Files

All paths below are relative to this skill's directory (`<skill-dir>`). Always invoke scripts
with `python3 <skill-dir>/scripts/...` (do not assume the current working directory is the
skill directory).

- `preferences.md` - the traveller's defaults (home airports, currency, bags, budgets,
  time value, constraints). **Read it first** and apply it unless the request overrides it.
- `references/sources.md` - source coverage, anti-bot priority, browser speed tactics, and
  optional zero-browser APIs/connectors.
- `references/hidden-costs.md` - fees the headline price usually leaves out.
- `scripts/build_links.py` - pre-filled search URLs with priority tiers (`P1`/`P2`/`P3`). Python 3.9+, stdlib only.
- `scripts/compare.py` - normalises offers into all-in cost, enforces preference constraints,
  ranks cross-mode within each `leg`, and totals combined trips. Stdlib only.
- `mcp/server.py` - optional MCP server exposing the two scripts as tools.

## Workflow

### 1. Pin the trip down

First, read `preferences.md`. If `Home city` or `Currency` still shows `[Not set yet...]`,
ask the user once (together with any missing trip dates/party) and save their answer back
into `preferences.md` so future searches are personalised automatically.

Needed per leg: origin, destination, date (and flexibility), party (adults, child ages),
bags, cabin. Per stay: place (neighbourhood if it matters), check-in/out, rooms, type
(hotel / apartment / any), budget. Fill gaps from `preferences.md`; ask the user only for
what cannot be defaulted (usually dates and party), in one short question.

Resolve places to IATA codes for flights (LON = all London airports, NYC = JFK/EWR/LGA,
SHA/PVG, TYO, BCN, PMI...).

### 2. Screen modes before searching

For each leg decide which modes are worth pricing; don't default to flights.
- Under ~700 km or city-centre to city-centre: price **rail** (and bus) alongside flights;
  add airport transfer time and cost to flights before comparing.
- Islands / sea crossings: price **ferry** as well as flights.
- Unsure what exists: check with web search or open the Rome2rio P1 link from
  `build_links.py ground` - it lists every mode with rough prices (estimates only).

### 3. Gather prices — 3-Layer Speed Funnel

Browser automation is slow and travel sites aggressively deploy anti-bot checks. Follow this
funnel instead of opening every site serially:

**Layer 0 — Zero-browser first (instant, <10s):**
1. **Travel connectors / MCP**: Use any travel tools the session exposes first (Kiwi.com,
   Expedia, Booking.com, Duffel, SerpApi, etc.). Pass bags into searches that accept them.
2. **Web search (no browser)**: Look up today's FX rate (e.g. ECB / Frankfurter / XE),
   airline baggage fee tables (Ryanair, easyJet, Vueling, Wizz), city/tourist taxes, and
   whether direct flights/trains exist — never waste browser turns on static fee tables.

**Layer 1 — Parallel Pass 1 on low-CAPTCHA aggregators (~60-90s):**
Generate links (pass `--tier 1` to see P1 fast sources first):

```bash
python3 <skill-dir>/scripts/build_links.py flight --from EDI --to BCN --depart 2026-12-20 --return 2026-12-27 --adults 2
python3 <skill-dir>/scripts/build_links.py stay --where "Barcelona, Spain" --checkin 2026-12-20 --checkout 2026-12-24 --adults 2
python3 <skill-dir>/scripts/build_links.py ground --from Barcelona --to Palma --depart 2026-12-24
```

- **Parallelise independent lookups**: If your runtime supports parallel browser subagents
  or multi-tab loading, launch independent categories in parallel in one turn (e.g., Worker A:
  flights, Worker B: stays, Worker C: ground/sea) instead of checking sites sequentially.
- **Start with P1 sources (in parallel)**:
  - **Flights -> Google Flights** (fast, rarely CAPTCHA, shows whole-party totals AND the
    Date Grid / Price Graph so you capture +/-1-3 day savings in the same visit).
  - **Stays -> Google Hotels + Airbnb** (Google Hotels aggregates Booking.com, Expedia,
    Agoda, and direct hotel rates with minimal bot friction, while Airbnb covers apartments
    and homes missing from Google Hotels; skip Airbnb only if the user explicitly asks for
    hotels only).
  - **Ground/Sea -> Rome2rio** (only proceed to operator forms if ground/sea is competitive).

**Layer 2 — Targeted Pass 2 + Fail-Fast Budget (only when it can flip the answer):**
- Open **Skyscanner / Kayak / Airline direct** when LCCs dominate, Google Flights lacks
  split/OTA fares, or the flight exceeds ~£150/person and needs a second source.
- Open **Booking.com / Vrbo** directly when you need to confirm exact room cancellation
  terms, taxes/city tax missing on Google Hotels, or compare whole-home alternatives to Airbnb.
- **Fail-fast**: On any CAPTCHA, bot wall, or >20s hang, stop immediately (0 retries),
  record the site as blocked, include its deep link in the report, and move on.
- **Visit budget**: Aim for 2-4 browser visits for a simple trip, max 6-8 for multi-leg.

**Target coverage (subject to anti-bot blocks — never silently skip a blocked source):**
| Category | Ideal coverage |
|---|---|
| Flights | 1 connector or Google Flights + 1 meta-search (Skyscanner/Kayak) or airline direct if LCC-heavy. |
| Rail | Rome2rio screen + operator's own site + 1 aggregator (Trainline/Omio) when rail is competitive. |
| Ferry | Direct Ferries + the operator. |
| Stays | Google Hotels (or Expedia/Booking connector) + Airbnb (default for any stay unless hotels-only) + Booking.com direct if terms/taxes are unclear. |

**Reading browser results** (see `references/sources.md` for per-site notes):
- Prefer page text / accessibility tree / single DOM extraction over multiple screenshots.
- Wait until streaming results finish ("Checked N of M providers", "100% complete") or note
  partial results.
- Record the **price basis**: per person vs total for the party, per night vs whole stay,
  taxes included or not. Sites differ, and this is the most common comparison error.
- Record **risk markers**: "2 bookings required", "self-transfer" (plus `connection_minutes`),
  basic fare without cabin bag, non-refundable.
- Take the top 3-5 per source after sorting by price, plus the fastest reasonable option.

### 4. Normalise and rank

Put shortlisted options into the `compare.py` JSON schema (example in
`examples/sample_offers.json`), setting:
- `leg` on every offer so **different modes for the same journey compete in one table**
  (e.g. flight + train both use `"leg": "EDI->LON (Dec 20)"`) and multi-city stays stay separate.
- `extras` from `references/hidden-costs.md` using `basis` (`total` | `per_person` |
  `per_night` | `per_person_per_night`) and `multiplier` (e.g. `2` for return bag fees) so
  the script does all multiplication.
- `fx`, `fx_source`, `fx_as_of` whenever currencies differ.
- `constraints` from `preferences.md` (`max_stops`, `min_self_transfer_minutes`, `min_rating`)
  so policy violations are flagged and excluded from `best_value`.

Pipe JSON via `stdin` (avoids creating stray files in the user's workspace):

```bash
python3 <skill-dir>/scripts/compare.py <<'EOF'
{ ... }
EOF
```

Use `--json` when you need the computed fields programmatically. Do all arithmetic with
`compare.py` — including combined multi-leg trip totals — never in your head.

### 5. Report

Lead with the answer:
1. **Recommendation** per leg and stay in one line each, with all-in party cost.
2. **Cheapest combined trip** total and **recommended combined trip** total (from `compare.py`),
   if multi-leg.
3. Comparison tables from `compare.py`, with a link per row.
4. Caveats: unconfirmed fees, self-transfer risk / policy violations, partial results,
   blocked sites (with their deep links), time each price was checked, FX rate & source used.
5. What would change the answer (e.g. "flying a day later saves £70", from Google Flights Date Grid).

Keep facts (prices seen, where, when) separate from judgement (which to pick and why).

## No browser or travel connectors? (Zero-Browser Mode)

If the session has neither travel connectors nor a browser tool, **do not fail or invent
prices** — switch cleanly to Zero-Browser Mode:

1. Run `build_links.py` to generate exact, pre-filled clickable links for every leg and stay.
2. Use **web search** (if available) to fetch today's FX rate, likely carriers/operators,
   airline baggage fees, local city/tourist taxes, and rough price ranges (clearly labelled
   as *web-search estimates, not live checkout quotes*).
3. Give the user the pre-filled links + the hidden-cost checklist, and offer a **Paste /
   Screenshot & Compare** loop: *"Click any 2-3 links above and paste the prices (or drop
   screenshots here) — I'll run `compare.py` immediately to add all hidden fees, convert
   currencies, and rank the true all-in winner."*
4. Optionally offer (once) to enable live browsing by adding a free browser MCP such as
   Playwright MCP (`npx -y @playwright/mcp@latest`) or Chrome DevTools MCP, or a travel
   connector like Kiwi.com MCP (see `AGENT_INSTALL.md`).
