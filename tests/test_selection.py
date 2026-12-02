from itertools import permutations
import tempfile
from pathlib import Path
import unittest

from src.planner import estimate_segments, plan
from src.routes import DATA, Routes, preview
from src.trips import Problem, Trips
from src.vehicles import VEHICLES


class SelectionTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes = Routes()

    def test_every_selectable_pair_uses_its_own_endpoints(self):
        count = 0
        for region in self.routes.catalog:
            for a, b in permutations(region["nodes"], 2):
                route = self.routes.select(a["id"], b["id"])
                for v in VEHICLES.values():
                    p = plan(route, start_id=a["id"], vehicle=v)
                    if p["safe"]:
                        self.assertEqual(p["legs"][0]["from_id"], a["id"])
                        self.assertEqual(p["legs"][-1]["to_id"], b["id"])
                        self.assertGreaterEqual(p["min_soc"], 10)
                count += 1
        self.assertEqual(count, 100)
        with self.assertRaises(ValueError):
            self.routes.select("hoian", "end")
        with self.assertRaises(ValueError):
            self.routes.select("vt_baria", "end")

    def test_range_and_highway_rate_change_with_car_and_weather(self):
        road = self.routes.select("start", "end")
        results = [preview(road, v, 58, "dry") for v in VEHICLES.values()]
        self.assertEqual(len({r["range_km"] for r in results}), len(VEHICLES))
        self.assertGreater(results[0]["highway_km"], 0)
        self.assertEqual(preview(road, VEHICLES["vf5"], 9, "dry")["range_km"], 0)
        self.assertLess(preview(road, VEHICLES["vf5"], 58, "rain")["range_km"],
                        preview(road, VEHICLES["vf5"], 58, "dry")["range_km"])
        streets = [dict(n, highway_km=0) for n in road["nodes"]]
        for v in VEHICLES.values():
            self.assertGreater(estimate_segments(road["nodes"], "dry", False, v)[0][-1],
                               estimate_segments(streets, "dry", False, v)[0][-1])

    def test_reverse_route_replan_retains_vehicle_and_selected_destination(self):
        local = DATA.parent / ".local"
        local.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=local) as tmp:
            trips = Trips(Path(tmp) / "test.sqlite3", self.routes)
            body = dict(origin="end", destination="longthanh", vehicle_id="vf5", soc=82, weather="dry")
            t = trips.create("driver", body)
            self.assertEqual(t["checkpoint"], "end")
            t = trips.change("driver", t["id"], "event", dict(revision=1, kind="traffic"))
            self.assertEqual(t["state"], "pending")
            expected = plan(self.routes.select("end","longthanh"), soc=82, start_id="end",
                            vehicle=VEHICLES["vf5"], traffic=True)
            self.assertEqual(t["proposal"], expected)
            self.assertEqual(trips.get("driver", t["id"])["vehicle_id"], "vf5")
            for invalid in (dict(origin="end", destination="end"), dict(vehicle_id="unknown")):
                with self.assertRaises(Problem):
                    trips.create("driver", body | invalid)
