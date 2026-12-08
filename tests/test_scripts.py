#!/usr/bin/env python3
"""Unit tests for scripts/build_links.py and scripts/compare.py (stdlib only)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import build_links as bl  # noqa: E402
import compare as cmp  # noqa: E402

try:
    import install as inst  # noqa: E402
except ImportError:
    inst = None


class TestBuildLinks(unittest.TestCase):
    def test_flight_links_priority_and_google_children_cabin(self):
        links = bl.flight_links(
            "edi", "bcn", "2026-12-20", "2026-12-27",
            adults=2, children_ages=[5, 9], cabin="premium_economy",
            direct_only=True, currency="EUR",
        )
        self.assertEqual([l["source"] for l in links], ["Google Flights", "Skyscanner", "Kayak"])
        self.assertEqual(links[0]["priority"], 1)

        gf_q = parse_qs(urlparse(links[0]["url"]).query)["q"][0]
        self.assertIn("2 adults and 2 children", gf_q)
        self.assertIn("premium economy class", gf_q)
        self.assertIn("nonstop", gf_q)
        self.assertEqual(parse_qs(urlparse(links[0]["url"]).query)["curr"][0], "EUR")

        self.assertIn("childrenv2=5%7C9", links[1]["url"])
        self.assertIn("/2adults/children-5-9/premium?", links[2]["url"])

    def test_flight_tier_filter(self):
        p1 = bl.flight_links("EDI", "LON", "2026-12-20", max_tier=1)
        self.assertEqual(len(p1), 1)
        self.assertEqual(p1[0]["source"], "Google Flights")

    def test_flight_validation_errors(self):
        with self.assertRaises(ValueError):
            bl.flight_links("Edinburgh", "BCN", "2026-12-20")
        with self.assertRaises(ValueError):
            bl.flight_links("EDI", "BCN", "2026-12-27", "2026-12-20")
        with self.assertRaises(ValueError):
            bl.flight_links("EDI", "BCN", "2026-12-20", cabin="supersonic")

    def test_stay_links_includes_google_hotels_and_children(self):
        links = bl.stay_links(
            "Barcelona, Spain", "2026-12-20", "2026-12-24",
            adults=2, children_ages=[6], max_per_night=150, currency="GBP",
        )
        self.assertEqual(links[0]["source"], "Google Hotels")
        self.assertEqual(links[0]["priority"], 1)
        gh_q = parse_qs(urlparse(links[0]["url"]).query)["q"][0]
        self.assertIn("2 adults and 1 child", gh_q)
        self.assertIn("under 150 GBP", gh_q)

        vrbo = next(l for l in links if l["source"] == "Vrbo")
        self.assertIn("children=1_6", vrbo["url"])

        p1 = bl.stay_links("Barcelona, Spain", "2026-12-20", "2026-12-24", max_tier=1)
        self.assertEqual([l["source"] for l in p1], ["Google Hotels", "Airbnb"])

    def test_stay_validation(self):
        with self.assertRaises(ValueError):
            bl.stay_links("Paris", "2026-12-20", "2026-12-20")

    def test_ground_links_synced_operators(self):
        links = bl.ground_links("Barcelona", "Palma", "2026-12-24")
        sources = {l["source"] for l in links}
        self.assertEqual(links[0]["source"], "Rome2rio")
        self.assertEqual(links[0]["priority"], 1)
        for expected in ("Trenitalia (IT)", "DB (DE)", "Alsa (ES)", "Megabus (UK)", "Trasmed"):
            self.assertIn(expected, sources)


class TestCompare(unittest.TestCase):
    def test_cross_mode_leg_grouping_and_combined_trip(self):
        data = {
            "base_currency": "GBP",
            "fx": {"EUR": 0.86},
            "fx_source": "ECB",
            "fx_as_of": "2026-12-07",
            "party": {"adults": 2, "children": 0},
            "time_value_per_hour": 15,
            "time_value_basis": "per_person",
            "offers": [
                {
                    "id": "flt1",
                    "leg": "EDI->LON (Dec 20)",
                    "category": "flight",
                    "source": "Google Flights",
                    "title": "BA direct | LHR",
                    "price": 70,
                    "currency": "GBP",
                    "price_basis": "per_person",
                    "extras": [
                        {"name": "airport transfers", "amount": 20, "currency": "GBP", "basis": "per_person"}
                    ],
                    "fees_complete": True,
                    "duration_minutes": 210,
                    "stops": 0,
                    "link": "https://example.com/flight(1)",
                },
                {
                    "id": "trn1",
                    "leg": "EDI->LON (Dec 20)",
                    "category": "train",
                    "source": "LNER",
                    "title": "LNER Waverley -> King's Cross",
                    "price": 130,
                    "currency": "GBP",
                    "price_basis": "total",
                    "fees_complete": True,
                    "duration_minutes": 270,
                    "stops": 0,
                },
                {
                    "id": "st1",
                    "leg": "London stay (2 nights)",
                    "category": "stay",
                    "source": "Booking.com",
                    "title": "Bloomsbury Hotel",
                    "price": 120,
                    "currency": "GBP",
                    "price_basis": "per_night",
                    "nights": 2,
                    "extras": [
                        {"name": "city fee", "amount": 5, "currency": "GBP", "basis": "per_person_per_night"}
                    ],
                    "fees_complete": True,
                    "rating": 8.5,
                },
            ],
        }
        r = cmp.compare(data, now=datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc))
        # Flight and train share the same leg table
        leg_offers = {o["id"]: o for o in r["offers"]["EDI->LON (Dec 20)"]}
        self.assertEqual(set(leg_offers.keys()), {"flt1", "trn1"})
        # flt1: 70*2 + 20*2 = 180; time score = 15 * 2 persons * 3.5h = 105 -> 285
        self.assertEqual(leg_offers["flt1"]["all_in_cost"], 180.0)
        self.assertEqual(leg_offers["flt1"]["value_score"], 285.0)
        # trn1: 130; time score = 15 * 2 * 4.5h = 135 -> 265 (wins both cheapest & best_value)
        self.assertEqual(r["summary"]["EDI->LON (Dec 20)"]["cheapest"], "trn1")
        self.assertEqual(r["summary"]["EDI->LON (Dec 20)"]["best_value"], "trn1")
        self.assertEqual(r["summary"]["EDI->LON (Dec 20)"]["fastest"], "flt1")

        # Stay: 120*2 + 5*2*2 = 260
        st1 = r["offers"]["London stay (2 nights)"][0]
        self.assertEqual(st1["all_in_cost"], 260.0)
        self.assertEqual(st1["per_night"], 130.0)

        # Combined trip totals: 130 + 260 = 390
        self.assertEqual(r["combined_trip"]["cheapest_total"], 390.0)
        self.assertEqual(r["combined_trip"]["recommended_total"], 390.0)

        md = cmp.to_markdown(r)
        self.assertIn("FX used: 1 EUR = 0.86 GBP (ECB 2026-12-07).", md)
        self.assertIn("BA direct \\| LHR", md)
        self.assertIn("https://example.com/flight%281%29" if "%28" in md else "https://example.com/flight(1%29", md)
        self.assertIn("Combined trip totals", md)

    def test_constraints_filter_best_value(self):
        data = {
            "base_currency": "GBP",
            "party": {"adults": 1},
            "constraints": {
                "max_stops": 1,
                "min_self_transfer_minutes": 180,
                "min_rating": {"5": 4.7, "10": 8.0},
            },
            "offers": [
                {
                    "id": "bad_st",
                    "leg": "L1",
                    "category": "flight",
                    "source": "Kiwi",
                    "price": 50,
                    "self_transfer": True,
                    "connection_minutes": 90,
                    "stops": 1,
                    "fees_complete": True,
                },
                {
                    "id": "good_flt",
                    "leg": "L1",
                    "category": "flight",
                    "source": "Google Flights",
                    "price": 120,
                    "self_transfer": False,
                    "stops": 0,
                    "fees_complete": True,
                },
                {
                    "id": "low_rated",
                    "leg": "S1",
                    "category": "stay",
                    "source": "Booking.com",
                    "price": 100,
                    "nights": 2,
                    "rating": 7.4,
                    "fees_complete": True,
                },
                {
                    "id": "good_stay",
                    "leg": "S1",
                    "category": "stay",
                    "source": "Airbnb",
                    "price": 140,
                    "nights": 2,
                    "rating": 4.85,
                    "fees_complete": True,
                },
            ],
        }
        r = cmp.compare(data)
        self.assertEqual(r["summary"]["L1"]["cheapest"], "bad_st")
        self.assertEqual(r["summary"]["L1"]["best_value"], "good_flt")
        self.assertEqual(r["summary"]["S1"]["cheapest"], "low_rated")
        self.assertEqual(r["summary"]["S1"]["best_value"], "good_stay")

    def test_extras_multiplier_and_backwards_compat(self):
        sample = json.loads((ROOT / "examples" / "sample_offers.json").read_text(encoding="utf-8"))
        r = cmp.compare(sample, now=datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc))
        f1 = next(o for o in r["offers"]["EDI->BCN (return)"] if o["id"] == "f1")
        # 30 EUR * 2p * 2ways * 0.86 + 6 GBP * 2p * 2ways = 103.20 + 24 = 127.20
        self.assertEqual(f1["extras_cost"], 127.20)
        # f2 has connection_minutes=120 < 180 -> ineligible, so f1 is best_value
        self.assertEqual(r["summary"]["EDI->BCN (return)"]["best_value"], "f1")

    def test_missing_fx_raises_input_error(self):
        with self.assertRaises(cmp.InputError):
            cmp.compare({
                "base_currency": "GBP",
                "offers": [{"id": "1", "category": "flight", "source": "X", "price": 100, "currency": "USD"}],
            })


@unittest.skipIf(inst is None, "install.py not present in installed skill directory")
class TestInstaller(unittest.TestCase):
    def test_auto_install_personalise_and_preserve_preferences(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp)
            (fake_home / ".gemini").mkdir()
            (fake_home / ".claude").mkdir()

            res = inst.install(
                target="auto",
                home=fake_home,
                home_city="Shanghai, China",
                home_airports="SHA, PVG",
                currency="cny",
                run_tests=False,
            )
            platforms = {item["platform"] for item in res["installed"]}
            self.assertEqual(platforms, {"agents", "antigravity", "claude"})
            self.assertTrue(res["preferences_updated"])
            self.assertFalse(res["preferences_needs_setup"])

            plugin_json = fake_home / ".gemini" / "config" / "plugins" / "travel-price-compare" / "plugin.json"
            self.assertTrue(plugin_json.exists())
            self.assertEqual(json.loads(plugin_json.read_text(encoding="utf-8"))["name"], "travel-price-compare")

            prefs = (fake_home / ".agents" / "skills" / "travel-price-compare" / "preferences.md").read_text(encoding="utf-8")
            self.assertIn("| Home city | Shanghai, China |", prefs)
            self.assertIn("| Home airports (in order) | SHA, PVG |", prefs)
            self.assertIn("| Currency | CNY |", prefs)

            # Re-running install without flags must preserve customised preferences
            res2 = inst.install(target="auto", home=fake_home, run_tests=False)
            self.assertFalse(res2["preferences_needs_setup"])
            prefs2 = (fake_home / ".agents" / "skills" / "travel-price-compare" / "preferences.md").read_text(encoding="utf-8")
            self.assertIn("| Home city | Shanghai, China |", prefs2)


if __name__ == "__main__":
    unittest.main()
