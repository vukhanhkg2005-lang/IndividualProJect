import json
import math
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from fetch_corridor import meters


class DirectedSegmentsTest(unittest.TestCase):
    def test_every_origin_destination_has_a_contiguous_directional_path(self):
        nodes = json.loads((ROOT / "data/corridor.json").read_text(encoding="utf-8"))["nodes"]
        snapshot = json.loads((ROOT / "data/segments.json").read_text(encoding="utf-8"))
        legs = snapshot["segments"]
        self.assertEqual(len(legs), 2*(len(nodes)-1))
        self.assertEqual(len(snapshot["sources"]), 4)
        for source in snapshot["sources"]:
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")
        for i, origin in enumerate(nodes):
            for j, destination in enumerate(nodes):
                if i == j:
                    continue
                with self.subTest(origin=origin["id"], destination=destination["id"]):
                    direction = 1 if i < j else -1
                    path = [legs[nodes[t]["id"] + "/" + nodes[t+direction]["id"]] for t in range(i,j,direction)]
                    for left, right in zip(path, path[1:]):
                        self.assertEqual(left["geometry"][-1], right["geometry"][0])
                    for node, xy in ((origin, path[0]["geometry"][0]), (destination, path[-1]["geometry"][-1])):
                        self.assertLess(meters((node["lat"], node["lon"]), xy[::-1]), 150)
        for leg in legs.values():
            self.assertGreater(leg["km"], 0)
            self.assertGreater(leg["drive_min"], 0)
            self.assertGreater(len(leg["geometry"]), 1)
            self.assertTrue(math.isfinite(leg["ascent_m"]) and leg["ascent_m"] >= 0)
            self.assertLessEqual(0, leg["highway_km"])
            self.assertLessEqual(leg["highway_km"], leg["km"] + .001)
            self.assertAlmostEqual(sum(s["km"] for s in leg["highway_steps"]), leg["highway_km"], places=3)
        self.assertTrue(any(leg["highway_km"] > 0 for leg in legs.values()))
        self.assertTrue(any(leg["geometry"] != legs["/".join(reversed(key.split("/")))]["geometry"][::-1]
                            for key, leg in legs.items()))
