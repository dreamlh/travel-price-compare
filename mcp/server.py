#!/usr/bin/env python3
"""Optional MCP server exposing the skill's deterministic helpers to any MCP client
(Claude Desktop, Claude Code, Cursor, Codex, Antigravity, Gemini CLI, ...).

It does NOT search the web by itself: the calling agent still gathers prices through its
own connectors or browser, then uses these tools to build search links and to rank offers
on a like-for-like, all-in basis. Search-only - there is no booking or payment tool.

Run:   pip install mcp  &&  python3 server.py        (stdio transport; works with SDK 1.x and 2.x)
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal, TypedDict

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as _Server  # noqa: E402
except ImportError:  # SDK 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # noqa: E402

import build_links as bl  # noqa: E402
import compare as cmp  # noqa: E402

mcp = _Server("travel-price-compare")

PriceBasis = Literal["total", "per_person", "per_night", "per_person_per_night"]


class ExtraInput(TypedDict, total=False):
    name: str
    amount: float
    currency: str
    basis: PriceBasis
    multiplier: float


class OfferInput(TypedDict, total=False):
    id: str
    leg: str
    category: Literal["flight", "train", "bus", "ferry", "stay", "car", "other"]
    source: str
    title: str
    price: float
    currency: str
    price_basis: PriceBasis
    nights: int | None
    extras: list[ExtraInput]
    fees_complete: bool
    duration_minutes: int | None
    stops: int | None
    self_transfer: bool
    connection_minutes: int | None
    refundable: bool | None
    rating: float | None
    link: str
    checked_at: str
    notes: str


class PartyInput(TypedDict, total=False):
    adults: int
    children: int


class ConstraintsInput(TypedDict, total=False):
    max_stops: int
    min_self_transfer_minutes: int
    min_rating: float | dict[str, float]


class CompareInput(TypedDict, total=False):
    base_currency: str
    fx: dict[str, float]
    fx_source: str
    fx_as_of: str
    party: PartyInput
    time_value_per_hour: float
    time_value_basis: Literal["per_party", "per_person"]
    penalties: dict[str, float]
    constraints: ConstraintsInput
    max_age_hours: float
    offers: list[OfferInput]


@mcp.tool()
def flight_search_links(origin_iata: str, destination_iata: str, depart: str,
                        return_date: str | None = None, adults: int = 1,
                        children_ages: list[int] | None = None, cabin: str = "economy",
                        direct_only: bool = False, currency: str = "USD",
                        max_tier: int | None = None) -> list[dict] | dict:
    """Pre-filled results-page URLs for Google Flights (P1), Skyscanner (P2), and Kayak (P2).
    Dates are YYYY-MM-DD; airports are 3-letter IATA codes (city codes like LON work).
    Set max_tier=1 for primary fast/low-CAPTCHA sources only. Nothing is booked."""
    try:
        return bl.flight_links(origin_iata, destination_iata, depart, return_date, adults,
                               children_ages, cabin, direct_only, currency, max_tier)
    except ValueError as e:
        return {"error": str(e)}


@mcp.tool()
def stay_search_links(where: str, checkin: str, checkout: str, adults: int = 1,
                      children_ages: list[int] | None = None, rooms: int = 1,
                      max_per_night: int | None = None, currency: str = "USD",
                      max_tier: int | None = None) -> list[dict] | dict:
    """Pre-filled results-page URLs for Google Hotels & Airbnb (P1), Booking.com & Vrbo (P2),
    and Hostelworld (P3). `where` is a place name like 'Barcelona, Spain'. Dates are YYYY-MM-DD."""
    try:
        return bl.stay_links(where, checkin, checkout, adults, children_ages, rooms,
                             max_per_night, currency, max_tier)
    except ValueError as e:
        return {"error": str(e)}


@mcp.tool()
def ground_search_links(origin: str, destination: str, depart: str | None = None,
                        max_tier: int | None = None) -> list[dict] | dict:
    """Rome2rio deep link (P1, all modes) plus train, bus and ferry operator sites to fill in."""
    try:
        return bl.ground_links(origin, destination, depart, max_tier)
    except ValueError as e:
        return {"error": str(e)}


@mcp.tool()
def compare_offers(data: CompareInput, markdown: bool = True) -> dict:
    """Rank offers by true all-in cost for the whole party, grouped by `leg` (cross-mode supported).
    Supports `extras` with per_person/per_night/multiplier, preference `constraints`, FX metadata,
    and automatic `combined_trip` totals for multi-leg trips. Returns computed fields and,
    if markdown=True, a ready-to-show report under the 'markdown' key."""
    try:
        r = cmp.compare(dict(data))
    except cmp.InputError as e:
        return {"error": str(e)}
    if markdown:
        r["markdown"] = cmp.to_markdown(r)
    return r


if __name__ == "__main__":
    mcp.run()
