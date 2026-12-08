# Sources: what each covers and how to read it

Deep-link formats were checked on 2026-12-07. If a link stops pre-filling, fall back to the
site's search form.

## Speed & browser-efficiency hierarchy

1. **Connectors / APIs first (fastest, zero CAPTCHA)**: Always use connected MCP tools before
   opening a browser.
2. **Web search for static/reference data (no browser)**: Fetch FX rates (ECB/XE), airline
   baggage fee tables, and city tourist taxes via web search instead of clicking through sites.
3. **Parallel browser fan-out**: When your agent supports parallel browser subagents or
   multiple tabs, run Flights, Stays, and Ground/Sea lookups concurrently in one turn.
4. **Primary sources first (P1 -> P2)**: Start with **Google Flights**, **Google Hotels +
   Airbnb** (Google Hotels excludes Airbnb inventory), and **Rome2rio**. Only open
   **Skyscanner**, **Kayak**, **Booking.com**, or **Vrbo** in Pass 2 when they can change
   the recommendation.
5. **Fail-fast**: On any CAPTCHA, PerimeterX/Cloudflare challenge, or >20s hang, abort
   immediately (0 retries), report "blocked" with the deep link, and move on.

## Connectors & optional zero-browser APIs

| Connector / tool | Covers | Notes |
|---|---|---|
| Kiwi.com `search-flight` | Flights incl. low-cost and virtual-interlined (self-transfer) combos | Accepts bags per passenger, flexible date ranges, `allow_self_transfer`, stop limits. Default currency EUR - set `currency`. Self-transfer combos are Kiwi's speciality and its risk. |
| Expedia `search_flights` | Flights (OTA inventory) | `filter_split_tickets` removes two-ticket combos. Pull the 1-3 best into your comparison. |
| Expedia `search_hotels` | Hotels, resorts, vacation rentals (VR) | Supports total/nightly price caps, ratings, amenities. |
| Booking.com `accommodations_search` | Hotels, apartments, guest houses, hostels | Then `accommodations_room_search` for exact room rates, cancellation terms and meal plans. |
| SerpApi (`google_flights`, `google_hotels`) | Structured Google Flights & Google Hotels results | Optional paid/freemium API or MCP wrapper. Eliminates ~80% of browser calls with sub-5s responses and zero CAPTCHAs. |
| Duffel API | Live airline offers (direct NDC + GDS) | Optional flight API with exact baggage/fare conditions; free sandbox, pay-per-order live. |
| Any other flight/hotel MCP | - | Use it as another source; record its price basis. |

Connector widgets are shown to the user directly; don't paste their full output again.
Take the best few from each into the normalised comparison.

## Browser sources

### Flights
| Site | Priority / Link | Reading notes |
|---|---|---|
| Google Flights | P1 / deeplink (`q=`) | **Start here.** Low CAPTCHA. First visit shows Google consent - choose "Reject all". Prices shown are round-trip **totals for the whole party** ("Prices include required taxes + fees"), bags excluded. Grab the **Date Grid / Price Graph** in the same visit to report +/-1-3 day savings. |
| Skyscanner | P2 / deeplink | Widest LCC/OTA coverage, stricter anti-bot (PerimeterX). Results stream in ("Checked N of M providers") - wait for N = M or note partial. Cards show "£X per passenger. Total cost £Y"; "2 bookings required" = separate tickets. |
| Kayak | P2 / deeplink | Progress shown as "% complete". Cards show "£X / person" and "£Y total". Labels self-transfer "hacks" explicitly. |
| Airline sites | P2 / form | Check only when one carrier dominates the shortlist: direct prices can be lower and bag fees are exact there. |

### Stays
| Site | Priority / Link | Reading notes |
|---|---|---|
| Google Hotels | P1 / deeplink (`q=`) | **Start here (hotels).** Low CAPTCHA. Aggregates Booking.com, Expedia, Agoda, and hotel direct prices on one screen (excludes Airbnb). Verify whether the card shows nightly or total stay price, and check if local city tax is excluded. |
| Airbnb | P1 / deeplink | **Start here in parallel (apartments/homes).** UK site shows "£X total" for the whole stay including fees (struck-through = pre-discount). Note cleaning fee if shown separately, cancellation policy, Superhost / Guest favourite. Warning: `price_max` can behave as stay total in total-price mode. |
| Booking.com | P2 / deeplink | `order=price` sorts cheapest first. Check whether prices include taxes and city tax; filters: review score, free cancellation, property type. |
| Vrbo | P2 / deeplink | May snap the destination to a nearby landmark and default to USD - fix both before reading. |
| Hostelworld | P3 / form | Budget / hostels. |

### Ground and sea
| Site | Priority / Link | Reading notes |
|---|---|---|
| Rome2rio | P1 / deeplink `/map/{from}/{to}` | **Start here.** Lists every mode with time and price ranges, labelled BEST / CHEAPEST. Estimates only - confirm on the operator only if ground/sea is competitive. |
| Trainline | P2 / form | Adds a booking fee; compare against the operator. Split-ticket savings in the UK. |
| National Rail (UK) | P2 / form | UK fares and timetables; buy from the train operator to avoid fees. |
| Renfe / Iryo / Ouigo | P2 / form | Spanish high-speed: check all three on shared routes; prices vary a lot by fare class and date. |
| SNCF Connect, Trenitalia, DB | P2 / form | Operator sites for FR / IT / DE. |
| Omio | P2 / form | One search over trains, buses, flights in Europe. |
| FlixBus / Alsa / Megabus | P2-P3 / form | Long-distance buses. |
| Direct Ferries, Baleària, Trasmed | P2-P3 / form | Ferries (e.g. Barcelona-Palma). Vehicle and cabin options change the price a lot. |

## General browser rules

- Read with page text / accessibility tree (single structured extraction); screenshot only when layout matters.
- Never sign in. Member-only prices are noted as "member price, needs login" and not used as the headline.
- Stop before any booking step. A results page plus the link is the deliverable.
