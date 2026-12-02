import json
import unittest
from itertools import pairwise

from src.planner import plan
from src.routes import DATA, Routes
from src.vehicles import VEHICLES


class CanThoCorridorTest(unittest.TestCase):
    def test_sourced_anchors_and_directional_legs(self):
        road = json.loads((DATA / "cantho.json").read_text(encoding="utf-8"))
        nodes = road["nodes"]
        self.assertEqual([n["id"] for n in nodes],
                         ["ct_saigon", "ct_mytho", "ct_caibe", "ct_vinhlong", "ct_cantho"])
        self.assertEqual(len(road["segments"]), 8)
        self.assertEqual(set(road["stations"]), {"ct_mytho", "ct_caibe", "ct_vinhlong"})
        for sequence in (nodes, nodes[::-1]):
            legs = [road["segments"][a["id"] + "/" + b["id"]]
                    for a, b in pairwise(sequence)]
            self.assertGreater(sum(leg["km"] for leg in legs), 170)
            for first, second in pairwise(legs):
                self.assertEqual(first["geometry"][-1], second["geometry"][0])
            for leg in legs:
                self.assertGreater(leg["drive_min"], 0)
                self.assertGreaterEqual(leg["ascent_m"], 0)
                self.assertLessEqual(leg["highway_km"], leg["km"])
        for node in nodes:
            self.assertRegex(node["place_source"], r"^https://www.openstreetmap.org/way/\d+$")
            if node["charger_kw"]:
                self.assertEqual(node["station_location"], "simulated")
                self.assertTrue(road["stations"][node["id"]]["places"])
        for source in road["sources"]:
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")

    def test_catalog_and_planner_both_directions(self):
        routes = Routes()
        region = next(r for r in routes.catalog if r["id"] == "cantho")
        self.assertEqual(len(region["nodes"]), 5)
        for start, end in (("ct_saigon", "ct_cantho"), ("ct_cantho", "ct_saigon")):
            corridor = routes.select(start, end)
            self.assertEqual(len(corridor["nodes"]), 5)
            for vehicle in VEHICLES.values():
                result = plan(corridor, soc=100, start_id=start, vehicle=vehicle)
                self.assertTrue(result["safe"], (vehicle.id, start, result))
                self.assertGreaterEqual(result["min_soc"], 10)
                self.assertEqual(result["legs"][-1]["to_id"], end)


if __name__ == "__main__":
    unittest.main()
