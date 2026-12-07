"""Offline scenario audit. Independent full-charge reachability and per-leg energy replay."""
import itertools
import json
import math
import platform
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.planner import plan


def consumption(nodes, rain, jam, vehicle=None):
    costs = []
    battery, city, highway, weight = (55, 18, 18, 1900) if vehicle is None else (
        vehicle.battery_kwh, vehicle.consumption_kwh_100km, vehicle.highway_kwh_100km, vehicle.loaded_kg)
    for a, b in zip(nodes, nodes[1:]):
        km = b["km"] - a["km"]
        motorway = min(km, max(0, b.get("highway_km", 0)))
        e = (city * (km - motorway) + highway * motorway) / 100 * (1.16 if rain else 1) * (1.15 if jam else 1)
        e += b["ascent_m"] * weight * 9.81 / (3600000 * .85)
        costs.append(math.ceil(e * 1.08 * 1000 / battery))
    return costs


def feasible(nodes, soc, costs, status):
    # A full charge at every reachable, usable stop maximizes onward range.
    if soc < 10:
        return False
    energy = int(10*soc)
    for node, cost in zip(nodes, costs):
        if node["charger_kw"] and status.get(node["id"]) not in ("offline", "full"):
            energy = 1000
        energy -= cost
        if energy < 100:
            return False
    return True


def audit_route(nodes, soc, costs, status, plan):
    ids = [n["id"] for n in nodes]
    current = 0
    battery = int(soc*10)
    stops = {s["id"]: s for s in plan["stops"]}
    violations = []
    if len(stops) != len(plan["stops"]):
        violations.append("duplicate_station")
    used_stops = set()
    for leg in plan["legs"]:
        i, j = ids.index(leg["from_id"]), ids.index(leg["to_id"])
        if current != i or j <= i:
            violations.append("path_discontinuity")
        if ids[i] in stops:
            used_stops.add(ids[i])
            stop = stops[ids[i]]
            if status.get(ids[i]) in ("offline", "full") or not nodes[i]["charger_kw"]:
                violations.append("unusable_station")
            if stop["charge_min"] <= 0 or round(stop["arrival_soc"]*10) != battery:
                violations.append("charge_transition")
            target = round(stop["departure_soc"]*10)
            if target <= battery:
                violations.append("charge_transition")
            battery = target
            if stop["amenity"] and not any(a["name"] == stop["amenity"] and
                    2*a["walk_min"] + a["visit_min"] <= stop["charge_min"] for a in nodes[i]["amenities"]):
                violations.append("activity_outside_window")
        if battery != round(leg["departure_soc"]*10) or battery > 1000:
            violations.append("energy_created")
        battery -= sum(costs[i:j])
        if battery < 100:
            violations.append("reserve")
        if battery <= 0:
            violations.append("dead_battery")
        if battery != round(leg["arrival_soc"]*10):
            violations.append("arrival_energy")
        current = j
    if current != len(nodes)-1:
        violations.append("incomplete")
    if used_stops != stops.keys():
        violations.append("unused_station")
    return violations


def run():
    c = json.loads((ROOT / "data/corridor.json").read_text(encoding="utf-8"))
    original = c["nodes"]
    stations = [n["id"] for n in original if n["charger_kw"]]
    feeds = [{}, {stations[len(stations)//2]: "full"}, {s: "offline" for s in stations},
             {s: "busy" for s in stations}, {s: "full" for s in stations[::2]}]
    counts, failures, timing = Counter(), [], []
    for index, soc, rain, jam, k in itertools.product([0, len(original)//2], [9,10,20,35,48,58,75,100],
                                                      [False,True], [False,True], range(len(feeds))):
        nodes, status = original[index:], feeds[k]
        costs = consumption(nodes, rain, jam)
        possible = feasible(nodes, soc, costs, status)
        counts["scenarios"] += 1
        counts["feasible"] += possible
        t0 = time.perf_counter_ns()
        p = plan(c, soc=soc, weather="rain" if rain else "dry", traffic=jam, statuses=status, start_id=nodes[0]["id"])
        timing.append((time.perf_counter_ns()-t0)/1e6)
        expected = ["station_feed","estimate_segments"]
        if soc >= 10:
            expected.append("best_schedule")
        expected.append("guard_reserve")
        if possible:
            expected.append("match_amenities")
        counts["correct_tool_chains"] += p["trace"] == expected
        counts["accepted"] += p["safe"]
        problems = audit_route(nodes, soc, costs, status, p) if p["safe"] else []
        counts["completed_safely"] += bool(p["safe"] and not problems)
        counts["dead_battery"] += "dead_battery" in problems
        counts["reserve_violations"] += "reserve" in problems
        counts["correctly_blocked"] += not possible and not p["safe"]
        if possible != p["safe"] or problems or p["trace"] != expected:
            failures.append(dict(start=nodes[0]["id"], soc=soc, rain=rain, jam=jam, feed=k, feasible=possible, errors=problems))
    return dict(scope="Simulated corridor, all decisions audited by independent reachability and energy replay.",
                python=platform.python_version(), counts=dict(counts), failures=failures,
                planner_p50_ms=round(statistics.median(timing),3),
                planner_p95_ms=round(sorted(timing)[math.ceil(.95*len(timing))-1],3))


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
    (ROOT / "eval/planner-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    sys.exit(bool(report["failures"]))
