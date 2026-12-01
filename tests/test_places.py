import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_places


class PlacesSnapshotTest(unittest.TestCase):
    def test_map_matches_station_and_nearby_places(self):
        places = json.loads(fetch_places.OUTPUT.read_text(encoding="utf-8"))
        corridor = json.loads((ROOT / "data/corridor.json").read_text(encoding="utf-8"))
        stations = {n["id"]: n for n in corridor["nodes"] if n["charger_kw"]}
        self.assertEqual(set(places["stations"]), set(stations))
        kinds = set()
        for key, entry in places["stations"].items():
            anchor = (stations[key]["lat"], stations[key]["lon"])
            self.assertEqual((entry["lat"], entry["lon"]), anchor)
            self.assertRegex(entry["extract"]["sha256"], r"^[a-f0-9]{64}$")
            self.assertTrue(entry["streets"])
            for street in entry["streets"]:
                self.assertGreaterEqual(len(street["points"]), 2)
                for lon, lat in street["points"]:
                    self.assertLessEqual(fetch_places.meters(anchor, (lat, lon)), places["radius_m"] + 121)
            for p in entry["places"]:
                kinds.add(p["category"])
                self.assertTrue(p["name"])
                self.assertRegex(p["source"], r"^https://www.openstreetmap.org/(node|way)/\d+$")
                self.assertLessEqual(p["distance_m"], places["radius_m"])
                self.assertAlmostEqual(fetch_places.meters(anchor, (p["lat"], p["lon"])), p["distance_m"], delta=1)
                self.assertGreaterEqual(p["walk_min"], 1)
                self.assertGreater(p["visit_min"], 0)
        self.assertEqual(kinds, {"food", "play", "rest"})

    def test_interrupted_refresh_retains_offline_snapshot(self):
        before = hashlib.sha256(fetch_places.OUTPUT.read_bytes()).digest()
        incomplete = {"places": [], "streets": []}
        with patch.object(fetch_places, "extract", side_effect=[incomplete, TimeoutError()]), \
                patch.object(fetch_places.time, "sleep"):
            self.assertEqual(fetch_places.main(), 1)
        self.assertEqual(hashlib.sha256(fetch_places.OUTPUT.read_bytes()).digest(), before)
