"""Compose only surveyed, connected, direction-specific segments."""
import json
from pathlib import Path

from .planner import estimate_segments

DATA = Path(__file__).resolve().parents[1] / "data"


def read(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class Routes:
    def __init__(self):
        self.legacy = read("corridor.json")
        self.places = read("places.json")
        self.segments = read("segments.json")["segments"]
        self.regions = {"south": self.legacy}
        for key, filename in (("central", "central.json"), ("vungtau", "vungtau.json"),
                              ("cantho", "cantho.json")):
            if (DATA / filename).exists():
                region = read(filename)
                self.regions[key] = region
                self.segments.update(region["segments"])
                self.places["stations"].update(region["stations"])
        self.catalog = [{"id": key, "name": region["title"], "nodes": [
            {k: n[k] for k in ("id", "name", "lat", "lon", "charger_kw")} for n in region["nodes"]]}
                        for key, region in self.regions.items()]
        if (DATA / "overview.json").exists():
            self.places["overview"] = read("overview.json")

    def select(self, origin, destination):
        for region in self.regions.values():
            ids = [n["id"] for n in region["nodes"]]
            if origin in ids and destination in ids and origin != destination:
                break
        else:
            raise ValueError("Hãy chọn hai địa điểm khác nhau trong cùng vùng dữ liệu.")
        first, last = ids.index(origin), ids.index(destination)
        step = 1 if first < last else -1
        nodes, geometry = [], []
        km = 0
        for i in range(first, last + step, step):
            node = dict(region["nodes"][i])
            station = self.places["stations"].get(node["id"])
            if station:
                node["amenities"] = station["places"]
            if nodes:
                seg = self.segments[nodes[-1]["id"] + "/" + node["id"]]
                km += seg["km"]
                node.update(segment_drive_min=seg["drive_min"], ascent_m=seg["ascent_m"], highway_km=seg["highway_km"])
                coords = seg["geometry"]
                geometry.extend(coords[1:] if geometry and coords[0] == geometry[-1] else coords)
            else:
                node.update(ascent_m=0, highway_km=0, segment_drive_min=0)
            node["km"] = km
            nodes.append(node)
        return dict(nodes=nodes, geometry=geometry, title=nodes[0]["name"] + " – " + nodes[-1]["name"])


def preview(route, vehicle, soc, weather):
    nodes = route["nodes"]
    cost = estimate_segments(nodes, weather, False, vehicle)[0][-1]
    distance = nodes[-1]["km"]
    rate = cost / 1000 * vehicle.battery_kwh / distance * 100
    available = max(0, soc / 100 - .1) * vehicle.battery_kwh
    return dict(title=route["title"], geometry=route["geometry"],
                nodes=[{k: n[k] for k in ("id","name","lat","lon","km","charger_kw")} for n in nodes],
                highway_km=round(sum(n["highway_km"] for n in nodes), 1), distance_km=round(distance, 1),
                rate=round(rate, 2), available_kwh=round(available, 2), range_km=int(available / rate * 100))
