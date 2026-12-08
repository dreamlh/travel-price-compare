#!/usr/bin/env python3
"""Build pre-filled search URLs (deep links) for travel comparison sites.

Search-only: every link opens a results page. Nothing here books or pays.
Standard library only, so any agent with Python can run it.

Usage
  python3 build_links.py flight --from EDI --to BCN --depart 2026-12-20 --return 2026-12-27 --adults 2
  python3 build_links.py stay --where "Barcelona, Spain" --checkin 2026-12-20 --checkout 2026-12-27 --adults 2
  python3 build_links.py ground --from Edinburgh --to London --depart 2026-12-20
  python3 build_links.py flight ... --tier 1       # primary fast/low-CAPTCHA sources only
  python3 build_links.py flight ... --json         # machine-readable output

Each link carries:
  kind      - 'deeplink' (URL already holds the search) or 'form' (fill the search form)
  priority  - 1 = primary/fast/low-CAPTCHA (Pass 1), 2 = secondary/cross-check (Pass 2), 3 = niche
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from urllib.parse import quote, urlencode

CABINS = {"economy", "premiumeconomy", "business", "first"}
GOOGLE_CABIN_LABELS = {
    "economy": "",
    "premiumeconomy": "premium economy class",
    "business": "business class",
    "first": "first class",
}


def _d(s: str) -> date:
    return date.fromisoformat(s)


def _iata(code: str, field: str) -> str:
    c = code.strip().upper()
    if len(c) != 3 or not c.isalpha():
        raise ValueError(f"{field} must be a 3-letter IATA airport/city code (got {code!r}); "
                         "flight deep links need codes, e.g. EDI, LON, BCN, PMI")
    return c


def _party_phrase(adults: int, children_count: int) -> str:
    parts = []
    if adults > 1 or children_count > 0:
        parts.append(f"{adults} {'adult' if adults == 1 else 'adults'}")
    if children_count > 0:
        parts.append(f"{children_count} {'child' if children_count == 1 else 'children'}")
    return " for " + " and ".join(parts) if parts else ""


def _filter_tier(links: list[dict], max_tier: int | None) -> list[dict]:
    if max_tier is None:
        return links
    return [l for l in links if l.get("priority", 2) <= max_tier]


def flight_links(origin: str, dest: str, depart: str, ret: str | None = None,
                 adults: int = 1, children_ages: list[int] | None = None,
                 cabin: str = "economy", direct_only: bool = False,
                 currency: str = "USD", max_tier: int | None = None) -> list[dict]:
    o, d = _iata(origin, "origin"), _iata(dest, "destination")
    dep = _d(depart)
    rt = _d(ret) if ret else None
    if rt and rt < dep:
        raise ValueError("return date is before departure date")
    if adults < 1:
        raise ValueError("adults must be >= 1")
    kids = children_ages or []
    cabin = cabin.lower().replace(" ", "").replace("_", "")
    if cabin not in CABINS:
        raise ValueError(f"cabin must be one of {sorted(CABINS)}")
    links = []

    # Priority 1: Google Flights (fast, low-CAPTCHA, shows party total + date grid / price insights)
    q = f"Flights from {o} to {d} on {dep.isoformat()}"
    if rt:
        q += f" through {rt.isoformat()}"
    else:
        q += " one way"
    q += _party_phrase(adults, len(kids))
    if GOOGLE_CABIN_LABELS[cabin]:
        q += f" {GOOGLE_CABIN_LABELS[cabin]}"
    if direct_only:
        q += " nonstop"
    links.append({
        "source": "Google Flights", "kind": "deeplink", "category": "flight", "priority": 1,
        "url": "https://www.google.com/travel/flights?" + urlencode({"q": q, "curr": currency, "hl": "en"}),
        "note": "Start here: fast, low-CAPTCHA, shows whole-party totals, bags filter, and Date Grid / Price Graph for +/-1-3 day savings."
                + (" Verify exact child ages in the passenger picker." if kids else ""),
    })

    # Priority 2: Skyscanner (widest LCC coverage, stricter anti-bot)
    path = f"{o.lower()}/{d.lower()}/{dep:%y%m%d}/" + (f"{rt:%y%m%d}/" if rt else "")
    sq = {"adultsv2": adults, "cabinclass": cabin, "rtn": 1 if rt else 0,
          "preferdirects": "true" if direct_only else "false"}
    if kids:
        sq["childrenv2"] = "|".join(str(a) for a in kids)
    links.append({
        "source": "Skyscanner", "kind": "deeplink", "category": "flight", "priority": 2,
        "url": f"https://www.skyscanner.net/transport/flights/{path}?{urlencode(sq)}",
        "note": "Meta-search across airlines and agents; widest low-cost coverage. "
                "Shown prices often exclude bags and card fees. Abort immediately if CAPTCHA appears.",
    })

    # Priority 2: Kayak (cross-check + explicit self-transfer labels)
    kp = f"{o}-{d}/{dep.isoformat()}" + (f"/{rt.isoformat()}" if rt else "")
    if adults > 1:
        kp += f"/{adults}adults"
    if kids:
        kp += "/children-" + "-".join(str(a) for a in kids)
    if cabin != "economy":
        kp += "/" + {"premiumeconomy": "premium", "business": "business", "first": "first"}[cabin]
    kq = {"sort": "price_a"}
    if direct_only:
        kq["fs"] = "stops=0"
    links.append({
        "source": "Kayak", "kind": "deeplink", "category": "flight", "priority": 2,
        "url": f"https://www.kayak.com/flights/{kp}?{urlencode(kq)}",
        "note": "Second meta-search to cross-check Google Flights / Skyscanner; labels self-transfer hacks.",
    })
    return _filter_tier(links, max_tier)


def stay_links(where: str, checkin: str, checkout: str, adults: int = 1,
               children_ages: list[int] | None = None, rooms: int = 1,
               max_per_night: int | None = None, currency: str = "USD",
               max_tier: int | None = None) -> list[dict]:
    ci, co = _d(checkin), _d(checkout)
    nights = (co - ci).days
    if nights <= 0:
        raise ValueError("checkout must be after checkin")
    if adults < 1:
        raise ValueError("adults must be >= 1")
    if rooms < 1:
        raise ValueError("rooms must be >= 1")
    kids = children_ages or []
    links = []

    # Priority 1: Google Hotels (aggregates Booking, Expedia, Agoda, direct rates; low-CAPTCHA)
    gq = f"Hotels in {where} from {ci.isoformat()} to {co.isoformat()}" + _party_phrase(adults, len(kids))
    if max_per_night:
        gq += f" under {max_per_night} {currency}"
    links.append({
        "source": "Google Hotels", "kind": "deeplink", "category": "stay", "priority": 1,
        "url": "https://www.google.com/travel/hotels?" + urlencode({"q": gq, "curr": currency, "hl": "en"}),
        "note": "Start here (hotels): fast, low-CAPTCHA, aggregates Booking/Expedia/Agoda/direct rates in one view. "
                "Check whether shown price is nightly or stay total and confirm taxes/city tax.",
    })

    # Priority 1: Airbnb (/s/{place}/homes) - Google Hotels does not cover Airbnb inventory
    aq: dict[str, object] = {"checkin": ci.isoformat(), "checkout": co.isoformat(),
                             "adults": adults, "currency": currency}
    if kids:
        aq["children"] = len(kids)
    if max_per_night:
        aq["price_max"] = max_per_night
    slug = quote(where.replace(", ", "--").replace(" ", "-"))
    airbnb_note = ("Start here (apartments/homes): Google Hotels does not list Airbnb. "
                   "Check 'display total price' so cleaning and service fees are included.")
    if max_per_night:
        airbnb_note += " Warning: in total-price mode Airbnb may treat price_max as stay total; clear filter if results look empty."
    links.append({
        "source": "Airbnb", "kind": "deeplink", "category": "stay", "priority": 1,
        "url": f"https://www.airbnb.com/s/{slug}/homes?" + urlencode(aq),
        "note": airbnb_note,
    })

    # Priority 2: Booking.com
    bq: list[tuple[str, object]] = [("ss", where), ("checkin", ci.isoformat()), ("checkout", co.isoformat()),
                                    ("group_adults", adults), ("no_rooms", rooms),
                                    ("group_children", len(kids)), ("selected_currency", currency),
                                    ("order", "price")]
    bq += [("age", a) for a in kids]
    booking_note = "Check whether the shown price includes taxes and city tax."
    if max_per_night:
        booking_note += f" Apply price filter <= {max_per_night} {currency}/night on page."
    links.append({
        "source": "Booking.com", "kind": "deeplink", "category": "stay", "priority": 2,
        "url": "https://www.booking.com/searchresults.html?" + urlencode(bq, quote_via=quote),
        "note": booking_note,
    })

    # Priority 2: Vrbo
    vq: dict[str, object] = {"destination": where, "startDate": ci.isoformat(),
                             "endDate": co.isoformat(), "adults": adults}
    if kids:
        vq["children"] = ",".join(f"1_{a}" for a in kids)
    vrbo_note = ("Whole-home rentals; useful for groups. May snap the destination to a nearby "
                 "landmark and default to USD - check both before reading prices.")
    if max_per_night:
        vrbo_note += f" Filter <= {max_per_night} {currency}/night on page."
    links.append({
        "source": "Vrbo", "kind": "deeplink", "category": "stay", "priority": 2,
        "url": "https://www.vrbo.com/search?" + urlencode(vq, quote_via=quote),
        "note": vrbo_note,
    })

    # Priority 3: Hostelworld
    links.append({
        "source": "Hostelworld", "kind": "form", "category": "stay", "priority": 3,
        "url": "https://www.hostelworld.com/",
        "note": "Budget and hostels; fill the search form.",
    })
    return _filter_tier(links, max_tier)


# Ground & sea transport: few operators expose stable deep links, so most are `form`.
# Synced with references/sources.md.
GROUND_SITES = [  # (name, url, priority, note)
    ("Trainline", "https://www.thetrainline.com/", 2,
     "UK and much of Europe; adds a booking fee, so compare with the operator's own site."),
    ("National Rail (UK)", "https://www.nationalrail.co.uk/", 2,
     "Official UK journey planner and fares; no booking fee when bought from the operator."),
    ("Omio", "https://www.omio.com/", 2, "European trains, buses and flights in one search."),
    ("Renfe (ES)", "https://www.renfe.com/", 2, "Spanish rail; usually cheapest on its own site."),
    ("Iryo (ES)", "https://iryo.eu/", 2, "High-speed competitor on Madrid/Barcelona/Valencia/Andalusia routes."),
    ("Ouigo (ES/FR)", "https://www.ouigo.com/", 2, "Low-cost high-speed; bags cost extra."),
    ("SNCF Connect (FR)", "https://www.sncf-connect.com/", 2, "French rail."),
    ("Trenitalia (IT)", "https://www.trenitalia.com/", 2, "Italian rail."),
    ("DB (DE)", "https://int.bahn.de/en", 2, "German and cross-border Central European rail."),
    ("FlixBus", "https://www.flixbus.com/", 2, "Cheapest long-distance buses in Europe and North America."),
    ("Alsa (ES)", "https://www.alsa.com/", 3, "Spanish long-distance buses."),
    ("Megabus (UK)", "https://uk.megabus.com/", 3, "Budget UK coaches."),
    ("Direct Ferries", "https://www.directferries.com/", 2, "Ferry meta-search, e.g. Barcelona-Mallorca."),
    ("Baleària", "https://www.balearia.com/", 2, "Balearic ferries, direct from the operator."),
    ("Trasmed", "https://www.trasmed.com/", 3, "Balearic ferries (Grimaldi Group), direct from the operator."),
]


def ground_links(origin: str, dest: str, depart: str | None = None,
                 max_tier: int | None = None) -> list[dict]:
    if depart:
        _d(depart)
    search = f" Search: {origin} -> {dest}" + (f" on {depart}" if depart else "") + "."
    links = [{
        "source": "Rome2rio", "kind": "deeplink", "category": "ground", "priority": 1,
        "url": f"https://www.rome2rio.com/map/{quote(origin.strip())}/{quote(dest.strip())}",
        "note": "Start here: every mode (train, bus, ferry, flight, drive) with rough prices; "
                "only open operator forms below if a ground/sea mode is competitive.",
    }]
    for name, url, prio, note in GROUND_SITES:
        links.append({
            "source": name, "kind": "form", "category": "ground", "priority": prio,
            "url": url, "note": note + search,
        })
    return _filter_tier(links, max_tier)


def _ages(s: str | None) -> list[int]:
    return [int(x) for x in s.split(",") if x.strip()] if s else []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("flight")
    f.add_argument("--from", dest="origin", required=True)
    f.add_argument("--to", dest="dest", required=True)
    f.add_argument("--depart", required=True)
    f.add_argument("--return", dest="ret")
    f.add_argument("--adults", type=int, default=1)
    f.add_argument("--children-ages", help="comma-separated, e.g. 5,9")
    f.add_argument("--cabin", default="economy")
    f.add_argument("--direct", action="store_true")
    f.add_argument("--currency", default="USD")

    s = sub.add_parser("stay")
    s.add_argument("--where", required=True)
    s.add_argument("--checkin", required=True)
    s.add_argument("--checkout", required=True)
    s.add_argument("--adults", type=int, default=1)
    s.add_argument("--children-ages")
    s.add_argument("--rooms", type=int, default=1)
    s.add_argument("--max-per-night", type=int)
    s.add_argument("--currency", default="USD")

    g = sub.add_parser("ground")
    g.add_argument("--from", dest="origin", required=True)
    g.add_argument("--to", dest="dest", required=True)
    g.add_argument("--depart")

    for sp in (f, s, g):
        sp.add_argument("--tier", type=int, choices=[1, 2, 3],
                        help="only emit sources up to this priority tier (1 = fastest / lowest CAPTCHA)")
        sp.add_argument("--json", action="store_true", help="print JSON instead of a list")

    a = p.parse_args(argv)
    try:
        if a.cmd == "flight":
            links = flight_links(a.origin, a.dest, a.depart, a.ret, a.adults, _ages(a.children_ages),
                                 a.cabin, a.direct, a.currency, a.tier)
        elif a.cmd == "stay":
            links = stay_links(a.where, a.checkin, a.checkout, a.adults, _ages(a.children_ages),
                               a.rooms, a.max_per_night, a.currency, a.tier)
        else:
            links = ground_links(a.origin, a.dest, a.depart, a.tier)
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    if a.json:
        print(json.dumps(links, indent=2, ensure_ascii=False))
    else:
        for l in links:
            print(f"[P{l['priority']} {l['kind']}] {l['source']}: {l['url']}\n    {l['note']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
