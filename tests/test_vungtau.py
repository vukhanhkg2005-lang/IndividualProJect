import json
import unittest
from itertools import pairwise

from src.routes import DATA, Routes
from src.planner import plan
from src.vehicles import VEHICLES


class VungTauCorridorTest(unittest.TestCase):
    def test_public_anchors_and_composable_road_legs(self):
        road = json.loads((DATA / "vungtau.json").read_text(encoding="utf-8"))
        nodes = road["nodes"]
        self.assertEqual([n["id"] for n in nodes],
                         ["vt_saigon", "vt_longthanh", "vt_baria", "vt_vungtau"])
        self.assertEqual(len(road["segments"]), 6)
        self.assertEqual(set(road["stations"]), {"vt_longthanh", "vt_baria"})
        for sequence in (nodes, nodes[::-1]):
            legs = [road["segments"][a["id"] + "/" + b["id"]]
                    for a, b in pairwise(sequence)]
            for a, b in pairwise(legs):
                self.assertEqual(a["geometry"][-1], b["geometry"][0])
            self.assertGreater(sum(leg["km"] for leg in legs), 90)
            for leg in legs:
                self.assertGreater(leg["drive_min"], 0)
                self.assertGreaterEqual(leg["ascent_m"], 0)
                self.assertLessEqual(leg["highway_km"], leg["km"] + .001)
        for node in nodes:
            self.assertRegex(node["place_source"], r"^https://www.openstreetmap.org/way/\d+$")
            if node["charger_kw"]:
                self.assertEqual(node["station_location"], "simulated")
                self.assertTrue(road["stations"][node["id"]]["places"])
        for source in road["sources"]:
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")

    def test_both_directions_keep_reserve(self):
        routes = Routes()
        for start, end in (("vt_saigon", "vt_vungtau"), ("vt_vungtau", "vt_saigon")):
            corridor = routes.select(start, end)
            for vehicle in VEHICLES.values():
                result = plan(corridor, soc=58, start_id=start, vehicle=vehicle)
                self.assertTrue(result["safe"])
                self.assertGreaterEqual(result["min_soc"], 10)
                self.assertEqual(result["legs"][-1]["to_id"], end)


if __name__ == "__main__":
    unittest.main()
