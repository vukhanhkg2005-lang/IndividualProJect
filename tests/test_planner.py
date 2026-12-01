import unittest

from src.planner import plan
from src.routes import Routes
from src.vehicles import VEHICLES


def corridor():
    nodes = []
    for identifier, km, kw in [("start", 0, 0), ("a", 80, 80), ("b", 117, 110), ("end", 230, 0)]:
        nodes.append(dict(id=identifier, name=identifier, lat=10.0, lon=106.0,
                          km=km, elevation_m=0, charger_kw=kw, amenities=[
                              dict(name="Cà phê", kind="cafe", walk_min=2, visit_min=5),
                              dict(name="Bữa trưa xa", kind="restaurant", walk_min=19, visit_min=30)]))
    return {"nodes": nodes}


class PlannerTests(unittest.TestCase):
    def test_closed_charger_and_realistic_amenity_duration(self):
        trip = plan(corridor())
        self.assertTrue(trip["safe"])
        self.assertEqual(len(trip["stops"]), 1)
        stop = trip["stops"][0]
        self.assertEqual(stop["amenity"], "Cà phê")
        other = plan(corridor(), statuses={stop["id"]: "full"})
        self.assertTrue(other["safe"])
        self.assertNotIn(stop["id"], [s["id"] for s in other["stops"]])
        self.assertGreaterEqual(min(l["arrival_soc"] for l in other["legs"]), 10)

    def test_all_closed_and_too_little_pin(self):
        tr = plan(corridor(), statuses={"a": "offline", "b": "full"})
        self.assertFalse(tr["safe"])
        self.assertEqual(tr["legs"], [])
        self.assertFalse(plan(corridor(), soc=9.99)["safe"])

    def test_replan_from_current_charger_and_destination(self):
        tr = plan(corridor(), start_id="b", soc=13)
        self.assertEqual(tr["legs"][0]["from_id"], "b")
        self.assertEqual(tr["stops"][0]["id"], "b")
        self.assertFalse(plan(corridor(), start_id="b", soc=13, statuses={"b": "offline"})["safe"])
        end = plan(corridor(), start_id="end", soc=10)
        self.assertTrue(end["safe"])
        self.assertEqual(end["total_min"], 0)

    def test_peak_consumption_is_accounted_for_even_if_destination_is_flat(self):
        road = corridor()
        dry = plan(road, soc=100)
        road["nodes"][1]["elevation_m"] = 1400
        hill = plan(road, soc=100)
        self.assertLess(hill["min_soc"], dry["min_soc"])
        self.assertLess(plan(corridor(), soc=100, weather="rain")["min_soc"], dry["min_soc"])

    def test_queue_is_in_elapsed_time_and_may_change_choice(self):
        tr = plan(corridor())
        old = tr["stops"][0]["id"]
        new = plan(corridor(), statuses={old: "busy"})
        self.assertNotIn(old, [s["id"] for s in new["stops"]])
        busy = plan(corridor(), statuses={"a": "busy", "b": "busy"})
        self.assertGreater(busy["total_min"], tr["total_min"])
        self.assertEqual(busy["total_min"], round(sum(s["charge_min"] + s["queue_min"] for s in busy["stops"])
                                                 + sum(l["drive_min"] for l in busy["legs"]), 1))

    def test_invalid_inputs(self):
        for kwargs in [dict(soc=True), dict(soc=float("nan")), dict(start_id="missing"),
                       dict(weather="storm"), dict(statuses={"a": "guess"}), dict(traffic="yes")]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                plan(corridor(), **kwargs)

    def test_shorter_nonfinal_charge_inserts_safe_intermediate_stop(self):
        route = Routes().select("start", "end")
        vehicle = VEHICLES["vf5"]
        baseline = plan(route, soc=25, vehicle=vehicle)
        self.assertEqual([s["id"] for s in baseline["stops"]], ["thaodien", "longkhanh"])
        shorter = plan(route, soc=25, vehicle=vehicle,
                       charge_override={"station_id": "thaodien", "minutes": 10})
        self.assertTrue(shorter["safe"])
        self.assertEqual(shorter["stops"][0]["id"], "thaodien")
        self.assertEqual(shorter["stops"][0]["charge_min"], 10)
        self.assertTrue(any(s["id"] in {"thuduc", "longthanh"} for s in shorter["stops"]))
        self.assertGreaterEqual(shorter["min_soc"], 10)

    def test_short_charge_with_no_reachable_intermediate_is_blocked(self):
        route = Routes().select("start", "end")
        shorter = plan(route, soc=25, vehicle=VEHICLES["vf5"],
                       statuses={"thuduc": "offline", "longthanh": "offline"},
                       charge_override={"station_id": "thaodien", "minutes": 5})
        self.assertFalse(shorter["safe"])
