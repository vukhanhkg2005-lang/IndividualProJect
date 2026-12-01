"""Refresh the offline station map extracts from six bounded OSM areas."""
import hashlib
import json
import math
import os
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from fetch_corridor import ROOT, meters

OUTPUT = ROOT / "data/places.json"
RADIUS = 2000
ROAD_TYPES = set(("motorway trunk primary secondary tertiary unclassified residential "
                  "living_street pedestrian service footway path cycleway steps "
                  "motorway_link trunk_link primary_link secondary_link tertiary_link").split())
GROUPS = {
    "food": {"restaurant": 20, "cafe": 8, "fast_food": 9, "food_court": 15, "ice_cream": 8,
             "bakery": 5, "convenience": 5, "supermarket": 8, "marketplace": 12},
    "play": {"playground": 12, "sports_centre": 25, "swimming_pool": 30, "theme_park": 45,
             "museum": 25, "gallery": 15, "attraction": 20, "cinema": 100, "arcade": 15},
    "rest": {"park": 8, "garden": 8, "picnic_site": 12, "viewpoint": 8, "library": 15,
             "rest_area": 8, "toilets": 5},
}
KINDS = {k: (cat, t) for cat, kinds in GROUPS.items() for k, t in kinds.items()}


def get_map(lat, lon):
    y = RADIUS / 110500
    x = y / math.cos(math.radians(lat))
    bbox = f"{lon-x:.6f},{lat-y:.6f},{lon+x:.6f},{lat+y:.6f}"
    url = "https://api.openstreetmap.org/api/0.6/map?bbox=" + bbox
    req = urllib.request.Request(url, headers={"User-Agent": "DamDien-EV/1.1 (local research; github.com/vukhanhkg2005-lang/IndividualProJect)"})
    with urllib.request.urlopen(req, timeout=65) as response:
        raw = response.read(80_000_001)
    if len(raw) > 80_000_000:
        raise ValueError("OSM extract exceeds size limit")
    return ET.fromstring(raw), {"url": url, "sha256": hashlib.sha256(raw).hexdigest()}


def extract(station):
    lat, lon = station["lat"], station["lon"]
    root, evidence = get_map(lat, lon)
    coords = {n.get("id"): (float(n.get("lat")), float(n.get("lon"))) for n in root.iterfind("node")}
    places, streets = [], []
    for obj in root:
        if obj.tag not in ("way", "node"):
            continue
        tags = {a.get("k"): a.get("v") for a in obj.iterfind("tag")}
        kind = next((tags.get(k) for k in ("amenity", "leisure", "shop", "tourism", "highway")
                     if tags.get(k) in KINDS), None)
        road = tags.get("highway") in ROAD_TYPES and obj.tag == "way"
        if not (road or kind):
            continue
        source = f"https://www.openstreetmap.org/{obj.tag}/{obj.get('id')}"
        xy = ([coords[obj.get("id")]] if obj.tag == "node" else
              [coords[p.get("ref")] for p in obj.iterfind("nd") if p.get("ref") in coords])
        if not xy:
            continue
        if road and len(xy) >= 2:
            # Split at viewport exits rather than drawing shortcuts across the map.
            run = []
            for a, b in xy:
                if meters((a, b), (lat, lon)) <= RADIUS + 120:
                    run.append([round(b, 6), round(a, 6)])
                else:
                    if len(run) >= 2:
                        streets.append(dict(name=tags.get("name", ""), kind=tags["highway"], points=run, source=source))
                    run = []
            if len(run) >= 2:
                streets.append(dict(name=tags.get("name", ""), kind=tags["highway"], points=run, source=source))
        name = tags.get("name", "").strip()
        if not kind or not name or tags.get("access") in ("no", "private"):
            continue
        if name.casefold().startswith(("nhà nội", "nhà riêng", "nhà ngoại")):
            continue
        points = xy[:-1] if len(xy) > 1 and xy[0] == xy[-1] else xy
        a, b = [sum(values) / len(points) for values in zip(*points)]
        distance = meters((a, b), (lat, lon))
        if distance <= RADIUS:
            category, minutes = KINDS[kind]
            places.append(dict(name=name, category=category, kind=kind, lat=round(a, 6),
                               lon=round(b, 6), walk_min=max(1, math.ceil(distance*1.4/65)),
                               visit_min=minutes, distance_m=round(distance), source=source))
    if not streets:
        raise ValueError("No street data returned for " + station["id"])
    places.sort(key=lambda p: (p["distance_m"], p["source"]))
    return dict(lat=lat, lon=lon, places=places, streets=streets, extract=evidence)


def main():
    nodes = json.loads((ROOT / "data/corridor.json").read_text(encoding="utf-8"))["nodes"]
    result = {"radius_m": RADIUS, "stations": {}, "attribution": "© OpenStreetMap contributors",
              "license": "https://www.openstreetmap.org/copyright"}
    tmp = None
    try:
        for station in (n for n in nodes if n["charger_kw"] > 0):
            entry = extract(station)
            result["stations"][station["id"]] = entry
            print(station["id"], len(entry["places"]), "places,", len(entry["streets"]), "streets", flush=True)
            time.sleep(1)
        result["fetched_utc"] = datetime.now(timezone.utc).isoformat()
        scratch = ROOT / ".local" / "refresh"
        scratch.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=scratch, mode="w", encoding="utf-8", delete=False) as f:
            tmp = Path(f.name)
            json.dump(result, f, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            f.write("\n")
        os.replace(tmp, OUTPUT)
    except (OSError, ValueError, ET.ParseError) as error:
        print(f"Refresh failed. Current snapshot retained. {error}", file=sys.stderr)
        return 1
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
