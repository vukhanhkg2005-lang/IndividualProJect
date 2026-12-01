"""Refresh a bounded public OSM/OSRM/DEM snapshot. The app never calls these services."""
import hashlib
import bisect
import json
import math
import os
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data/corridor.json"
SEEDS = [
    ("start", "TP.HCM", 10.7764, 106.6983, 0),
    ("thaodien", "Thảo Điền", 10.8024, 106.7419, 60),
    ("thuduc", "Thủ Đức", 10.8413, 106.8075, 45),
    ("longthanh", "Long Thành", 10.7892, 106.9474, 65),
    ("longkhanh", "Long Khánh", 10.9319, 107.2442, 80),
    ("xuanloc", "Xuân Lộc", 10.9282, 107.4030, 65),
    ("tannghia", "Tân Nghĩa", 10.8320, 107.5860, 50),
    ("end", "Phan Thiết", 10.9280, 108.1021, 0),
]
KINDS = {"cafe": 6, "fast_food": 9, "restaurant": 20, "food_court": 15,
         "park": 8, "bakery": 5, "convenience": 5, "supermarket": 8}
OCM = ("https://raw.githubusercontent.com/openchargemap/ocm-export/"
       "8e3bedca48ca94807d96b2f5e7ee02cffe63ae54/data/VN/OCM-461659.json")


def fetch(url, sources):
    req = urllib.request.Request(url, headers={"User-Agent": "DamDien-EV-PoC/1.0 (open corridor research)"})
    with urllib.request.urlopen(req, timeout=30) as response:
        raw = response.read(20_000_001)
    if len(raw) > 20_000_000:
        raise ValueError("response too large")
    sources.append({"url": url, "sha256": hashlib.sha256(raw).hexdigest()})
    return raw


def meters(a, b):
    x = math.radians(b[1] - a[1]) * math.cos(math.radians((a[0] + b[0]) / 2))
    y = math.radians(b[0] - a[0])
    return math.hypot(x, y) * 6371000


def nearby(lat, lon, sources):
    box = f"{lon-.009:.5f},{lat-.009:.5f},{lon+.009:.5f},{lat+.009:.5f}"
    raw = fetch("https://api.openstreetmap.org/api/0.6/map?bbox=" + box, sources)
    xml = ET.fromstring(raw)
    coords = {n.get("id"): (float(n.get("lat")), float(n.get("lon"))) for n in xml.findall("node")}
    result = []
    for obj in xml:
        tags = {t.get("k"): t.get("v") for t in obj.findall("tag")}
        kind = tags.get("amenity") or tags.get("leisure") or tags.get("shop")
        if tags.get("name", "").casefold().startswith(("nhà nội", "nhà riêng", "nhà ngoại")):
            continue
        if kind not in {*KINDS, "charging_station"} or tags.get("access") in ("private", "no"):
            continue
        if obj.tag == "node":
            xy = coords[obj.get("id")]
        elif obj.tag == "way":
            members = [coords[n.get("ref")] for n in obj.findall("nd") if n.get("ref") in coords]
            if not members:
                continue
            xy = tuple(sum(a)/len(a) for a in zip(*members))
        else:
            continue
        if meters((lat, lon), xy) <= 1200 and (tags.get("name") or kind == "charging_station"):
            result.append(dict(kind=kind, name=tags.get("name", "Trạm sạc OSM"), xy=xy,
                               source=f"https://www.openstreetmap.org/{obj.tag}/{obj.get('id')}"))
    return sorted(result, key=lambda p: (meters((lat, lon), p["xy"]), p["source"]))


def snapshot():
    sources, nodes = [], []
    for identifier, name, lat, lon, kw in SEEDS:
        ocm = None
        if identifier == "thuduc":
            ocm = json.loads(fetch(OCM, sources))
            if ocm["DataProviderID"] != 1 or ocm["ID"] != 461659:
                raise ValueError("unexpected charging source")
            lat, lon = ocm["AddressInfo"]["Latitude"], ocm["AddressInfo"]["Longitude"]
        pois = nearby(lat, lon, sources) if kw else []
        station = next((p for p in pois if p["kind"] == "charging_station"), None)
        food = [p for p in pois if p["kind"] in KINDS]
        if not ocm and (station or food):
            lat, lon = (station or food[0])["xy"]
        amenities = []
        for p in sorted(food, key=lambda p: meters((lat, lon), p["xy"])):
            distance = meters((lat, lon), p["xy"])
            if distance <= 500:
                amenities.append(dict(name=p["name"], kind=p["kind"], walk_min=max(1, math.ceil(distance*1.4/65)),
                                      visit_min=KINDS[p["kind"]], source=p["source"]))
        nodes.append(dict(id=identifier, name=name, lat=round(lat, 6), lon=round(lon, 6),
                          charger_kw=kw, station_source=OCM if ocm else (station["source"] if station else None),
                          station_location="ocm" if ocm else ("osm" if station else ("simulated" if kw else "endpoint")),
                          amenities=amenities[:6]))
    via = ";".join(f'{n["lon"]},{n["lat"]}' for n in nodes)
    url = "https://router.project-osrm.org/route/v1/driving/" + via + "?steps=true&geometries=geojson&overview=simplified"
    routing = json.loads(fetch(url, sources))
    route = routing["routes"][0]
    if routing["code"] != "Ok" or len(route["legs"]) != len(nodes)-1:
        raise ValueError("missing routed legs")
    # For each leg sample 5 intervals along the routed polyline, including its endpoint.
    samples = [routing["waypoints"][0]["location"]]
    km = 0
    nodes[0].update(km=0, ascent_m=0, segment_drive_min=0)
    for node, leg in zip(nodes[1:], route["legs"]):
        points = [xy for step in leg["steps"] for xy in step["geometry"]["coordinates"]]
        lengths = [0.]
        for a, b in zip(points, points[1:]):
            lengths.append(lengths[-1] + meters(a[::-1], b[::-1]))
        for i in range(1, 6):
            index = bisect.bisect_left(lengths, lengths[-1]*i/5)
            samples.append(points[min(index, len(points)-1)])
        km += leg["distance"]/1000
        node.update(km=round(km, 3), segment_drive_min=round(leg["duration"]/60, 3))
    latitude = ",".join(str(p[1]) for p in samples)
    longitude = ",".join(str(p[0]) for p in samples)
    dem = json.loads(fetch(f"https://api.open-meteo.com/v1/elevation?latitude={latitude}&longitude={longitude}", sources))["elevation"]
    if len(dem) != len(samples) or not all(type(v) in (float, int) and math.isfinite(v) for v in dem):
        raise ValueError("incomplete DEM")
    for i, n in enumerate(nodes):
        n["elevation_m"] = dem[5*i]
        if i:
            elevations = dem[5*(i-1):5*i+1]
            n["ascent_m"] = round(sum(max(0, b-a) for a, b in zip(elevations, elevations[1:])), 1)
    return dict(title="TP.HCM – Phan Thiết", fetched_utc=datetime.now(timezone.utc).isoformat(),
                nodes=nodes, geometry=route["geometry"]["coordinates"], sources=sources,
                attribution="© OpenStreetMap contributors, ODbL. Open Charge Map Contributors, CC BY 4.0. Elevation: Copernicus DEM GLO-90 via Open-Meteo.",
                simulation="All charging powers, occupancy, weather scenarios and visit/walk durations are simulated.")


def main():
    try:
        data = snapshot()
        with NamedTemporaryFile(mode="w", delete=False, encoding="utf-8", dir=OUTPUT.parent) as f:
            json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
        os.replace(f.name, OUTPUT)
    except Exception as exc:
        print(f"Refresh failed ({type(exc).__name__}: {exc}); existing snapshot retained.", file=sys.stderr)
        return 1
    print([(n["name"], n["km"], n["station_location"], len(n["amenities"])) for n in data["nodes"]])
    return 0


if __name__ == "__main__":
    sys.exit(main())
