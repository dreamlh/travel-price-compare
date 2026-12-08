#!/usr/bin/env python3
"""Normalise travel offers from any source into a true all-in party cost and rank them.

Standard library only. Reads a JSON file (or stdin) shaped like:

{
  "base_currency": "GBP",
  "fx": {"EUR": 0.86, "USD": 0.79},      # value of 1 unit in base currency
  "fx_source": "ECB / Frankfurter",      # optional: shown in report header
  "fx_as_of": "2026-12-07",              # optional: shown in report header
  "party": {"adults": 2, "children": 0},
  "time_value_per_hour": 15,              # optional, base currency; 0 = rank on money only
  "time_value_basis": "per_party",        # optional: per_party (default) | per_person
  "penalties": {"self_transfer": 40, "per_stop": 10, "non_refundable": 0},  # optional
  "constraints": {                        # optional: flags violations & filters best_value
    "max_stops": 1,
    "min_self_transfer_minutes": 180,
    "min_rating": {"5": 4.7, "10": 8.0}
  },
  "max_age_hours": 6,                     # optional: flag prices checked longer ago
  "offers": [
    {
      "id": "kiwi-1",
      "leg": "EDI->BCN (Dec 20)",         # optional: group cross-mode / multi-leg offers; defaults to category
      "category": "flight",               # flight | train | bus | ferry | stay | car | other
      "source": "Kiwi.com",
      "title": "EDI -> BCN Vueling direct",
      "price": 182.4, "currency": "EUR",
      "price_basis": "total",             # total | per_person | per_night | per_person_per_night
      "nights": null,                     # needed for per_night bases
      "extras": [                         # costs the headline price does not include
        {"name": "checked bag", "amount": 30, "currency": "EUR", "basis": "per_person", "multiplier": 2},
        {"name": "airport bus both ends", "amount": 12, "currency": "GBP", "basis": "per_person"}
      ],
      "fees_complete": false,             # true once taxes/fees/bags are all known
      "duration_minutes": 150,            # door-to-door travel time (consistent within a leg)
      "stops": 0, "self_transfer": false, "connection_minutes": null, "refundable": false,
      "rating": null,                     # stays: guest score (5-point or 10-point scale)
      "link": "https://...",
      "checked_at": "2026-12-07T20:30:00Z",
      "notes": ""
    }
  ]
}

Usage:  python3 compare.py offers.json            # markdown report
        python3 compare.py offers.json --json     # JSON with computed fields
        cat offers.json | python3 compare.py      # stdin (avoids writing temp files)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone

DEFAULT_PENALTIES = {"self_transfer": 40.0, "per_stop": 10.0, "non_refundable": 0.0}
VALID_BASES = {"total", "per_person", "per_night", "per_person_per_night"}
VALID_TV_BASES = {"per_party", "per_person"}


class InputError(ValueError):
    pass


def _to_base(amount: float, cur: str, base: str, fx: dict) -> float:
    cur = (cur or base).upper()
    if cur == base:
        return float(amount)
    if cur not in fx:
        raise InputError(f"no fx rate for {cur} -> {base}; add it to 'fx'")
    return float(amount) * float(fx[cur])


def _party_size(party: dict) -> int:
    n = int(party.get("adults", 1)) + int(party.get("children", 0))
    if n <= 0:
        raise InputError("party size must be >= 1")
    return n


def _scale_amount(unit_amount: float, basis: str, n: int, nights: int | None,
                  context: str, multiplier: float = 1.0) -> float:
    if basis not in VALID_BASES:
        raise InputError(f"{context}: unknown basis {basis!r} (expected one of {sorted(VALID_BASES)})")
    if basis == "total":
        scaled = unit_amount
    elif basis == "per_person":
        scaled = unit_amount * n
    else:
        if not nights or nights <= 0:
            raise InputError(f"{context}: basis {basis!r} needs positive 'nights'")
        scaled = unit_amount * nights * (n if basis == "per_person_per_night" else 1)
    return scaled * float(multiplier)


def _check_constraints(o: dict, constraints: dict) -> list[str]:
    violations: list[str] = []
    if not constraints:
        return violations

    max_stops = constraints.get("max_stops")
    if max_stops is not None and o.get("stops") is not None and o["stops"] > max_stops:
        violations.append(f"exceeds max stops ({o['stops']} > {max_stops})")

    min_st = constraints.get("min_self_transfer_minutes")
    if (min_st is not None and o.get("self_transfer")
            and o.get("connection_minutes") is not None
            and o["connection_minutes"] < min_st):
        violations.append(f"self-transfer too tight ({_dur(o['connection_minutes'])} < {_dur(min_st)})")

    min_rating = constraints.get("min_rating")
    rating = o.get("rating")
    if min_rating is not None and rating is not None and o.get("category") == "stay":
        r = float(rating)
        if isinstance(min_rating, dict):
            scale_key = "5" if r <= 5.0 else "10"
            thresh = min_rating.get(scale_key)
            if thresh is not None and r < float(thresh):
                violations.append(f"rating below threshold ({r:g} < {float(thresh):g})")
        else:
            thresh = float(min_rating)
            if (r <= 5.0 and thresh <= 5.0 and r < thresh) or (r > 5.0 and thresh > 5.0 and r < thresh):
                violations.append(f"rating below threshold ({r:g} < {thresh:g})")
    return violations


def normalise(offer: dict, base: str, fx: dict, party: dict, constraints: dict | None = None) -> dict:
    o = dict(offer)
    flags: list[str] = []
    cur = o.get("currency") or base
    basis = o.get("price_basis", "total")
    n = _party_size(party)
    nights = o.get("nights")
    oid = o.get("id")

    headline = _to_base(o["price"], cur, base, fx)
    if headline < 0:
        raise InputError(f"offer {oid}: price cannot be negative")
    core = _scale_amount(headline, basis, n, nights, f"offer {oid}")

    extras_total = 0.0
    for e in o.get("extras", []):
        if "amount" not in e:
            raise InputError(f"offer {oid}: extra missing 'amount': {e}")
        e_base = _to_base(e["amount"], e.get("currency", cur), base, fx)
        e_basis = e.get("basis", "total")
        e_mult = e.get("multiplier", 1.0)
        extras_total += _scale_amount(
            e_base, e_basis, n, nights, f"offer {oid} extra {e.get('name', '?')!r}", e_mult
        )

    o["group"] = o.get("leg") or o["category"]
    o["core_cost"] = round(core, 2)
    o["extras_cost"] = round(extras_total, 2)
    o["all_in_cost"] = round(core + extras_total, 2)
    o["per_person"] = round((core + extras_total) / n, 2)
    if o.get("category") == "stay" and nights:
        o["per_night"] = round((core + extras_total) / nights, 2)

    if not o.get("fees_complete", False):
        flags.append("fees not confirmed")
    if o.get("self_transfer"):
        conn = f" ({_dur(o['connection_minutes'])})" if o.get("connection_minutes") else ""
        flags.append(f"self-transfer{conn}: missed connection is your risk")
    if o.get("refundable") is False:
        flags.append("non-refundable")

    violations = _check_constraints(o, constraints or {})
    o["policy_violations"] = violations
    o["eligible"] = len(violations) == 0
    flags.extend(violations)
    o["flags"] = flags
    return o


def score(o: dict, tv: float, pen: dict, party_size: int = 1, tv_basis: str = "per_party") -> float:
    s = o["all_in_cost"]
    if tv and o.get("duration_minutes"):
        effective_tv = tv * party_size if tv_basis == "per_person" else tv
        s += effective_tv * o["duration_minutes"] / 60
    s += pen.get("per_stop", 0) * (o.get("stops") or 0)
    if o.get("self_transfer"):
        s += pen.get("self_transfer", 0)
    if o.get("refundable") is False:
        s += pen.get("non_refundable", 0)
    return round(s, 2)


def _stale(o: dict, max_age_h: float | None, now: datetime) -> bool:
    if not max_age_h or not o.get("checked_at"):
        return False
    try:
        t = datetime.fromisoformat(o["checked_at"].replace("Z", "+00:00"))
    except ValueError:
        return False
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return (now - t).total_seconds() / 3600 > max_age_h


def compare(data: dict, now: datetime | None = None) -> dict:
    base = data.get("base_currency", "GBP").upper()
    fx = {k.upper(): v for k, v in (data.get("fx") or {}).items()}
    party = data.get("party") or {"adults": 1}
    n = _party_size(party)
    tv = float(data.get("time_value_per_hour", 0) or 0)
    tv_basis = data.get("time_value_basis", "per_party")
    if tv_basis not in VALID_TV_BASES:
        raise InputError(f"unknown time_value_basis {tv_basis!r} (expected one of {sorted(VALID_TV_BASES)})")
    pen = {**DEFAULT_PENALTIES, **(data.get("penalties") or {})}
    constraints = data.get("constraints") or {}
    now = now or datetime.now(timezone.utc)
    offers = data.get("offers") or []
    if not offers:
        raise InputError("no offers given")

    out = []
    for raw in offers:
        for req in ("id", "category", "source", "price"):
            if req not in raw:
                raise InputError(f"offer missing '{req}': {raw}")
        o = normalise(raw, base, fx, party, constraints)
        o["value_score"] = score(o, tv, pen, party_size=n, tv_basis=tv_basis)
        if _stale(o, data.get("max_age_hours"), now):
            o["flags"].append("price check is old, re-check")
        out.append(o)

    by_group: dict[str, list] = {}
    for o in out:
        by_group.setdefault(o["group"], []).append(o)

    summary: dict[str, dict] = {}
    cheapest_picks: dict[str, str] = {}
    rec_picks: dict[str, str] = {}
    cheapest_total = 0.0
    rec_total = 0.0
    rec_value_total = 0.0

    for grp, items in by_group.items():
        items.sort(key=lambda x: x["all_in_cost"])
        cheapest = items[0]
        timed = [i for i in items if i.get("duration_minutes")]
        fastest = min(timed, key=lambda x: x["duration_minutes"]) if timed else None
        eligible = [i for i in items if i["eligible"]]
        pool = eligible if eligible else items
        best = min(pool, key=lambda x: x["value_score"])
        summary[grp] = {
            "cheapest": cheapest["id"],
            "fastest": fastest["id"] if fastest else None,
            "best_value": best["id"],
            "all_ineligible": len(eligible) == 0,
            "spread": round(items[-1]["all_in_cost"] - cheapest["all_in_cost"], 2),
        }
        cheapest_picks[grp] = cheapest["id"]
        rec_picks[grp] = best["id"]
        cheapest_total += cheapest["all_in_cost"]
        rec_total += best["all_in_cost"]
        rec_value_total += best["value_score"]

    combined = None
    if len(by_group) >= 2:
        combined = {
            "cheapest_total": round(cheapest_total, 2),
            "cheapest_picks": cheapest_picks,
            "recommended_total": round(rec_total, 2),
            "recommended_value_score": round(rec_value_total, 2),
            "recommended_picks": rec_picks,
        }

    result = {
        "base_currency": base,
        "fx": fx,
        "fx_source": data.get("fx_source"),
        "fx_as_of": data.get("fx_as_of"),
        "party_size": n,
        "time_value_per_hour": tv,
        "time_value_basis": tv_basis,
        "penalties": pen,
        "constraints": constraints,
        "summary": summary,
        "combined_trip": combined,
        "offers": by_group,
    }
    return result


def _dur(m) -> str:
    if not m:
        return "-"
    m = int(round(m))
    return f"{m // 60}h{m % 60:02d}"


def _md_cell(val: object) -> str:
    return str(val).replace("|", "\\|").replace("\r\n", " ").replace("\n", " ").strip()


def _md_url(url: str) -> str:
    return url.strip().replace(" ", "%20").replace(")", "%29")


def to_markdown(r: dict) -> str:
    b = r["base_currency"]
    lines = [f"All prices are all-in for {r['party_size']} traveller(s), in {b}."]
    if r.get("fx"):
        fx_pairs = ", ".join(f"1 {k} = {v} {b}" for k, v in sorted(r["fx"].items()))
        fx_meta = " ".join(x for x in [r.get("fx_source"), r.get("fx_as_of")] if x)
        lines.append(f"FX used: {fx_pairs}" + (f" ({fx_meta})." if fx_meta else "."))
    if r["time_value_per_hour"]:
        basis_lbl = "per person" if r.get("time_value_basis") == "per_person" else "per party"
        lines.append(f"Best value = all-in cost + {b}{r['time_value_per_hour']:g}/h ({basis_lbl}) travel time + "
                     f"penalties {r['penalties']}.")
    if r.get("combined_trip"):
        ct = r["combined_trip"]
        lines.append(f"**Combined trip totals** — Cheapest: **{b} {ct['cheapest_total']:,.2f}** "
                     f"| Recommended: **{b} {ct['recommended_total']:,.2f}**.")

    for grp, items in r["offers"].items():
        s = r["summary"][grp]
        stay = all(i.get("category") == "stay" for i in items)
        heading = grp.title() if grp == items[0].get("category") else grp
        lines += ["", f"## {heading}", ""]
        if s.get("all_ineligible"):
            lines.append("> Warning: every option in this group violates a preference constraint; "
                         "showing lowest-score fallback as best value.\n")
        if stay:
            lines += ["| | Option | Source | All-in | Per night | Per person | Extras | Rating | Flags | Link |",
                      "|---|---|---|---:|---:|---:|---:|---|---|---|"]
        else:
            lines += ["| | Mode | Option | Source | All-in | Per person | Extras | Time | Stops | Flags | Link |",
                      "|---|---|---|---|---:|---:|---:|---|---|---|---|"]
        for o in items:
            tags = []
            if o["id"] == s["cheapest"]:
                tags.append("cheapest")
            if o["id"] == s["fastest"]:
                tags.append("fastest")
            if o["id"] == s["best_value"]:
                tags.append("best value")
            link = f"[open]({_md_url(o['link'])})" if o.get("link") else ""
            title = _md_cell(o.get("title", o["id"]))
            source = _md_cell(o["source"])
            flags_str = _md_cell("; ".join(o["flags"]) or "-")
            if stay:
                pn = f"{o['per_night']:,.2f}" if o.get("per_night") is not None else "-"
                rating = o.get("rating") if o.get("rating") is not None else "-"
                lines.append(
                    f"| {', '.join(tags)} | {title} | {source} | {o['all_in_cost']:,.2f} | "
                    f"{pn} | {o['per_person']:,.2f} | {o['extras_cost']:,.2f} | {rating} | "
                    f"{flags_str} | {link} |"
                )
            else:
                mode = _md_cell(o["category"])
                stops = o.get("stops") if o.get("stops") is not None else "-"
                lines.append(
                    f"| {', '.join(tags)} | {mode} | {title} | {source} | {o['all_in_cost']:,.2f} | "
                    f"{o['per_person']:,.2f} | {o['extras_cost']:,.2f} | "
                    f"{_dur(o.get('duration_minutes'))} | {stops} | {flags_str} | {link} |"
                )
        lines.append(f"\nSpread cheapest to dearest: {b} {s['spread']:,.2f}")
    return "\n".join(lines)


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    as_json = "--json" in argv
    paths = [a for a in argv if a != "--json"]
    try:
        raw = open(paths[0], encoding="utf-8").read() if paths else sys.stdin.read()
        r = compare(json.loads(raw))
    except (InputError, json.JSONDecodeError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(r, indent=2, ensure_ascii=False) if as_json else to_markdown(r))
    return 0


if __name__ == "__main__":
    sys.exit(main())
