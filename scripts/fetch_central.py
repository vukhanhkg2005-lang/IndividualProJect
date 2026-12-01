"""Build the second, independent offline corridor from public market landmarks."""
import json
import math
import os
import sys
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from fetch_corridor import ROOT, fetch
from fetch_places import extract
from fetch_routes import direction

OUTPUT = ROOT / "data/central.json"
MARKETS = [
    ("danang", "Đà Nẵng · Chợ Hàn", 204885903, 0),
    ("bacmyan", "Bắc Mỹ An", 118614280, 60),
    ("nguhanhson", "Ngũ Hành Sơn · Chợ Non Nước", 1326324217, 50),
    ("hoian", "Hội An · Chợ Hội An", 35952504, 0),
]


def landmark(identifier, name, osm_id, kw, sources):
    doc = ET.fromstring(fetch(f"https://api.openstreetmap.org/api/0.6/way/{osm_id}/full", sources))
    way = doc.find(f"way[@id='{osm_id}']")
    xy = {n.get("id"): (float(n.get("lat")), float(n.get("lon"))) for n in doc.iterfind("node")}
    if way is None:
        raise ValueError("Landmark missing")
    tags = {t.get("k"): t.get("v") for t in way.iterfind("tag")}
    if not tags.get("name"):
        raise ValueError("Landmark has no public name")
    refs = dict.fromkeys(n.get("ref") for n in way.iterfind("nd"))
    lat, lon = [round(sum(v)/len(refs), 6) for v in zip(*(xy[r] for r in refs))]
    return {"id": identifier, "name": name, "place_name": tags["name"],
            "place_source": f"https://www.openstreetmap.org/way/{osm_id}",
            "lat": lat, "lon": lon, "charger_kw": kw, "station_source": None,
            "station_location": "simulated" if kw else "endpoint", "amenities": []}


def main():
    sources, nodes, stations = [], [], {}
    scratch = ROOT / ".local" / "refresh"
    tmp = None
    try:
        for market in MARKETS:
            nodes.append(landmark(*market, sources))
            time.sleep(1)
        segments = direction(nodes, sources)
        segments.update(direction(list(reversed(nodes)), sources))
        km = 0
        geometry = []
        for i, node in enumerate(nodes):
            if i:
                leg = segments[nodes[i-1]["id"] + "/" + node["id"]]
                km += leg["km"]
                geometry.extend(leg["geometry"][1:] if geometry else leg["geometry"])
                node.update(km=round(km, 4), segment_drive_min=leg["drive_min"], ascent_m=leg["ascent_m"])
                node["lon"], node["lat"] = leg["geometry"][-1]
            else:
                node.update(km=0, segment_drive_min=0, ascent_m=0)
                node["lon"], node["lat"] = segments[node["id"] + "/" + nodes[1]["id"]]["geometry"][0]
            if node["charger_kw"]:
                station = extract(node)
                sources.append(station["extract"])
                stations[node["id"]] = station
                node["amenities"] = [p for p in station["places"] if p["distance_m"] <= 500][:6]
                time.sleep(1)
        lat = ",".join(str(n["lat"]) for n in nodes)
        lon = ",".join(str(n["lon"]) for n in nodes)
        dem = json.loads(fetch(f"https://api.open-meteo.com/v1/elevation?latitude={lat}&longitude={lon}", sources))["elevation"]
        if len(dem) != len(nodes) or not all(type(v) in (float, int) and math.isfinite(v) for v in dem):
            raise ValueError("Incomplete waypoint DEM")
        for n, z in zip(nodes, dem):
            n["elevation_m"] = z
        result = {"title": "Đà Nẵng – Hội An", "nodes": nodes, "geometry": geometry,
                  "segments": segments, "stations": stations, "sources": sources,
                  "fetched_utc": datetime.now(timezone.utc).isoformat(),
                  "attribution": "© OpenStreetMap contributors, ODbL. OSRM road directions. Copernicus DEM GLO-90 via Open-Meteo. See docs/central.md.",
                  "simulation": "The two charger locations, powers, availability and dwell times are simulated. Markets and their public map data are real."}
        scratch.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=scratch, mode="w", encoding="utf-8", delete=False) as f:
            tmp = Path(f.name)
            json.dump(result, f, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
            f.write("\n")
        os.replace(tmp, OUTPUT)
    except (OSError, ValueError, KeyError, ET.ParseError) as e:
        print(f"Refresh failed, snapshot retained: {e}", file=sys.stderr)
        return 1
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
    print(f"{len(nodes)} anchors, {len(segments)} directed road legs, {km:.3f} km")
    for k, s in stations.items():
        print(k, len(s["places"]), "places,", len(s["streets"]), "street geometries")
    return 0


if __name__ == "__main__":
    sys.exit(main())
