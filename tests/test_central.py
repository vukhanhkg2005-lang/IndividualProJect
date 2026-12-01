import json
import unittest
from itertools import pairwise
from pathlib import Path


DATA = Path(__file__).resolve().parents[1] / "data"


class CentralCorridorTest(unittest.TestCase):
    def test_composable_directed_segments_and_public_midpoint_maps(self):
        route = json.loads((DATA / "central.json").read_text(encoding="utf-8"))
        south = json.loads((DATA / "corridor.json").read_text(encoding="utf-8"))
        nodes = route["nodes"]
        self.assertEqual([n["id"] for n in nodes], ["danang", "bacmyan", "nguhanhson", "hoian"])
        self.assertFalse({n["id"] for n in nodes} & {n["id"] for n in south["nodes"]})
        self.assertEqual(len(route["segments"]), 6)
        for sequence in (nodes, nodes[::-1]):
            legs = [route["segments"][a["id"] + "/" + b["id"]] for a,b in pairwise(sequence)]
            for a,b in pairwise(legs):
                self.assertEqual(a["geometry"][-1], b["geometry"][0])
            self.assertGreater(sum(g["km"] for g in legs), 20)
            for n, g in zip(sequence, legs):
                self.assertLess(abs(n["lon"] - g["geometry"][0][0]), .002)
                self.assertLess(abs(n["lat"] - g["geometry"][0][1]), .002)
                self.assertGreater(g["drive_min"], 0)
                self.assertGreaterEqual(g["ascent_m"], 0)
                self.assertLessEqual(g["highway_km"], g["km"] + .001)
        for n in nodes:
            self.assertRegex(n["place_source"], r"^https://www.openstreetmap.org/way/\d+$")
            if n["charger_kw"]:
                self.assertEqual(n["station_location"], "simulated")
                s = route["stations"][n["id"]]
                self.assertEqual((s["lat"], s["lon"]), (n["lat"], n["lon"]))
                self.assertTrue(s["streets"])
                self.assertTrue(s["places"])
                for p in s["places"]:
                    self.assertLessEqual(p["distance_m"], 2250)
                    self.assertTrue(p["source"].startswith("https://www.openstreetmap.org/"))
        for source in route["sources"]:
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")
