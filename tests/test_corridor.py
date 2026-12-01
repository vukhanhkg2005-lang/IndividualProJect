import json
import unittest
from pathlib import Path


class SnapshotTest(unittest.TestCase):
    def test_route_provenance_and_distances(self):
        path = Path(__file__).resolve().parents[1] / "data/corridor.json"
        c = json.loads(path.read_text(encoding="utf-8"))
        nodes = c["nodes"]
        self.assertEqual([nodes[0]["id"], nodes[-1]["id"]], ["start", "end"])
        self.assertEqual(len(set(n["id"] for n in nodes)), len(nodes))
        self.assertTrue(all(a["km"] < b["km"] for a, b in zip(nodes, nodes[1:])))
        self.assertTrue(any(n["station_location"] == "ocm" and n["station_source"] for n in nodes))
        self.assertGreater(len(c["geometry"]), len(nodes))
        for n in nodes:
            self.assertGreaterEqual(n["ascent_m"], 0)
            for a in n["amenities"]:
                self.assertTrue(a["source"].startswith("https://www.openstreetmap.org/"))
        for item in c["sources"]:
            self.assertRegex(item["sha256"], r"^[a-f0-9]{64}$")
